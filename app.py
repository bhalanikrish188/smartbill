from pathlib import Path
from decimal import Decimal
from datetime import timedelta
from flask import Flask, jsonify, redirect, render_template, request, send_from_directory, session, url_for
from flask_login import current_user, logout_user
from werkzeug.middleware.proxy_fix import ProxyFix
from flask_wtf.csrf import CSRFError
from config import Config
from extensions import csrf, db, login_manager
from routes import ALL_BLUEPRINTS


def create_app(config_class=Config) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_class)

    if app.config["ENV"] == "production":
        required = {
            "SECRET_KEY": app.config["SECRET_KEY"],
            "DATABASE_URL": app.config["DATABASE_URL"],
            "OTP_PEPPER": app.config["OTP_PEPPER"],
            "BACKUP_ENCRYPTION_KEY": app.config["BACKUP_ENCRYPTION_KEY"],
        }
        if not app.config["SMS_DEV_MODE"]:
            required.update({
                "TWILIO_ACCOUNT_SID": app.config["TWILIO_ACCOUNT_SID"],
                "TWILIO_AUTH_TOKEN": app.config["TWILIO_AUTH_TOKEN"],
                "TWILIO_FROM_NUMBER": app.config["TWILIO_FROM_NUMBER"],
            })
        missing = [name for name, value in required.items() if not value]
        if missing:
            raise RuntimeError(f"Missing production environment variables: {', '.join(missing)}")
        if app.config["SECRET_KEY"] == "smartbill-dev-secret-change-in-production":
            raise RuntimeError("A production SECRET_KEY is required.")
        if app.config["OTP_PEPPER"] == "smartbill-dev-otp-pepper-change-in-production":
            raise RuntimeError("A production OTP_PEPPER is required.")
        if app.config["SMS_PROVIDER"] != "twilio" and not app.config["SMS_DEV_MODE"]:
            raise RuntimeError("Production requires Twilio unless SMS_DEV_MODE is explicitly enabled.")
        if app.config["SQLALCHEMY_DATABASE_URI"].startswith("sqlite"):
            raise RuntimeError("Production requires a secure cloud database.")
        app.config["SESSION_COOKIE_SECURE"] = True
        app.config["PREFERRED_URL_SCHEME"] = "https"
        app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)

    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)
    Path(app.config["GENERATED_INVOICES_FOLDER"]).mkdir(parents=True, exist_ok=True)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    # Import models so SQLAlchemy metadata is registered
    import models  # noqa: F401

    for bp in ALL_BLUEPRINTS:
        app.register_blueprint(bp)

    @app.before_request
    def enforce_server_session():
        if not current_user.is_authenticated:
            return None
        from models.user import UserSession
        from models.shop import utcnow

        server_session = UserSession.query.filter_by(
            session_id=session.get("_smartbill_session_id"), revoked_at=None
        ).first()
        now = utcnow()
        inactivity_limit = timedelta(seconds=app.config["SESSION_INACTIVITY_SECONDS"])
        if (
            not server_session
            or server_session.expires_at <= now
            or server_session.last_active_at + inactivity_limit <= now
        ):
            if server_session:
                server_session.revoked_at = now
            db.session.commit()
            logout_user()
            session.clear()
            return redirect(url_for("auth.login"))

        server_session.last_active_at = now
        db.session.commit()
        from services.tenant import set_database_shop_context

        set_database_shop_context(current_user.shop_id)
        from services.backup_service import ensure_daily_backup

        try:
            ensure_daily_backup(current_user.shop_id)
        except RuntimeError as exc:
            app.logger.warning("Automatic backup skipped: %s", exc)
        set_database_shop_context(current_user.shop_id)
        return None

    @app.after_request
    def add_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Permissions-Policy"] = "camera=(self), geolocation=(), microphone=()"
        if app.config["ENV"] == "production":
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response

    @app.route("/sw.js")
    def service_worker():
        return send_from_directory(
            app.static_folder,
            "sw.js",
            mimetype="application/javascript",
            max_age=0,
        )

    @app.template_filter("inr")
    def format_inr(value):
        try:
            num = float(value or 0)
            return f"₹{num:,.2f}"
        except (TypeError, ValueError):
            return "₹0.00"

    @app.template_filter("qtyfmt")
    def format_qty(value):
        try:
            num = float(value or 0)
            return f"{num:g}"
        except (TypeError, ValueError):
            return "0"

    @app.errorhandler(CSRFError)
    def handle_csrf_error(exc):
        if request.is_json or request.path.startswith("/api/"):
            return jsonify({"error": f"Security token error: {exc.description}"}), 400
        return render_template("errors/error.html", code=400, title="Session Expired", message=exc.description), 400

    @app.errorhandler(403)
    def forbidden(_exc):
        if request.is_json or request.path.startswith("/api/"):
            return jsonify({"error": "Access denied."}), 403
        return render_template("errors/error.html", code=403, title="Access Denied", message="You do not have permission to perform this action."), 403

    @app.errorhandler(404)
    def not_found(_exc):
        if request.is_json or request.path.startswith("/api/"):
            return jsonify({"error": "Requested resource was not found."}), 404
        return render_template("errors/error.html", code=404, title="Not Found", message="The page or record you requested could not be found."), 404

    with app.app_context():
        db.create_all()
        from sqlalchemy import event, insert, select, update
        from models.shop import BackupSnapshot, Shop, ShopSyncState, utcnow

        def mark_shop_sync_objects(session, _flush_context, _instances):
            shop_ids = set()
            objects = []
            for obj in list(session.new) + list(session.dirty) + list(session.deleted):
                if isinstance(obj, (ShopSyncState, BackupSnapshot)):
                    continue
                shop_id = getattr(obj, "shop_id", None)
                if shop_id:
                    shop_ids.add(int(shop_id))
                elif isinstance(obj, Shop):
                    objects.append(obj)
            session.info["sync_shop_ids"] = shop_ids
            session.info["sync_shop_objects"] = objects

        def touch_shop_sync_state(session, _flush_context):
            shop_ids = session.info.pop("sync_shop_ids", set())
            shop_objects = session.info.pop("sync_shop_objects", [])
            for obj in shop_objects:
                if obj.id:
                    shop_ids.add(int(obj.id))
            connection = session.connection()
            for shop_id in shop_ids:
                revision = connection.execute(
                    select(ShopSyncState.revision).where(ShopSyncState.shop_id == shop_id)
                ).scalar_one_or_none()
                if revision is None:
                    connection.execute(
                        insert(ShopSyncState).values(
                            shop_id=shop_id,
                            revision=1,
                            updated_at=utcnow(),
                        )
                    )
                else:
                    connection.execute(
                        update(ShopSyncState)
                        .where(ShopSyncState.shop_id == shop_id)
                        .values(revision=revision + 1, updated_at=utcnow())
                    )

        event.listen(db.session, "before_flush", mark_shop_sync_objects)
        event.listen(db.session, "after_flush_postexec", touch_shop_sync_state)

        # Add columns for existing local SQLite development databases when models evolve.
        if app.config["SQLALCHEMY_DATABASE_URI"].startswith("sqlite"):
            from sqlalchemy import text

            def ensure_sqlite_columns(table, columns):
                existing = {row[1] for row in db.session.execute(text(f"PRAGMA table_info({table})")).fetchall()}
                for name, definition in columns:
                    if name not in existing:
                        db.session.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {definition}"))

            ensure_sqlite_columns("shops", [
                ("pan", "VARCHAR(20) NOT NULL DEFAULT ''"),
                ("registration_number", "VARCHAR(100) NOT NULL DEFAULT ''"),
                ("stamp_path", "VARCHAR(255) NOT NULL DEFAULT ''"),
            ])
            ensure_sqlite_columns("customers", [
                ("pan", "VARCHAR(20) NOT NULL DEFAULT ''"),
                ("financial_year", "VARCHAR(9) NOT NULL DEFAULT '2026-27'"),
            ])
            ensure_sqlite_columns("shop_settings", [
                ("account_holder_name", "VARCHAR(120) NOT NULL DEFAULT ''"),
                ("account_type", "VARCHAR(40) NOT NULL DEFAULT ''"),
                ("brand_color", "VARCHAR(7) NOT NULL DEFAULT '#1E7A45'"),
                ("invoice_heading", "VARCHAR(40) NOT NULL DEFAULT 'INVOICE'"),
                ("payment_terms", "TEXT NOT NULL DEFAULT ''"),
                ("return_policy", "TEXT NOT NULL DEFAULT ''"),
                ("show_gstin", "BOOLEAN NOT NULL DEFAULT 1"),
                ("show_pan", "BOOLEAN NOT NULL DEFAULT 1"),
                ("show_bank_details", "BOOLEAN NOT NULL DEFAULT 1"),
                ("show_upi_qr", "BOOLEAN NOT NULL DEFAULT 1"),
            ])
            ensure_sqlite_columns("products", [("hsn_sac", "VARCHAR(32) NOT NULL DEFAULT ''")])
            ensure_sqlite_columns("invoices", [("financial_year", "VARCHAR(9) NOT NULL DEFAULT '2026-27'")])
            ensure_sqlite_columns("invoice_items", [("hsn_sac_snapshot", "VARCHAR(32) NOT NULL DEFAULT ''")])
            ensure_sqlite_columns("invoices", [
                ("customer_name_override", "VARCHAR(150) NOT NULL DEFAULT ''"),
                ("hide_customer_name", "BOOLEAN NOT NULL DEFAULT 0"),
                ("coupon_offer_id", "INTEGER"),
                ("coupon_code", "VARCHAR(64) NOT NULL DEFAULT ''"),
                ("coupon_name", "VARCHAR(150) NOT NULL DEFAULT ''"),
                ("coupon_discount", "NUMERIC(12,2) NOT NULL DEFAULT 0"),
                ("previous_outstanding", "NUMERIC(12,2) NOT NULL DEFAULT 0"),
                ("current_invoice_outstanding", "NUMERIC(12,2) NOT NULL DEFAULT 0"),
                ("total_customer_outstanding", "NUMERIC(12,2) NOT NULL DEFAULT 0"),
            ])

            # Rebuild users once so existing accounts keep their data while email becomes optional
            # and phone becomes a globally unique login identity.
            user_columns = {
                row[1]: row
                for row in db.session.execute(text("PRAGMA table_info(users)")).fetchall()
            }
            user_indexes = db.session.execute(
                text("PRAGMA index_list(users)")
            ).fetchall()
            phone_is_unique = False
            for index_row in user_indexes:
                if index_row[2] != 1:
                    continue
                index_columns = db.session.execute(
                    text(f"PRAGMA index_info('{index_row[1]}')")
                ).fetchall()
                if [row[2] for row in index_columns] == ["phone"]:
                    phone_is_unique = True
                    break
            needs_user_migration = (
                "mobile_verified" not in user_columns
                or "email_verified" not in user_columns
                or user_columns["email"][3] == 1
                or not phone_is_unique
            )
            if needs_user_migration:
                from models.user import User

                db.session.execute(text("PRAGMA foreign_keys=OFF"))
                db.session.commit()
                db.session.execute(text("ALTER TABLE users RENAME TO users_legacy"))
                for index_name in (
                    "ix_users_email",
                    "ix_users_shop_id",
                    "ix_users_shop_role",
                ):
                    db.session.execute(text(f"DROP INDEX IF EXISTS {index_name}"))
                db.session.commit()
                User.__table__.create(bind=db.engine)
                db.session.execute(
                    text(
                        """
                        INSERT INTO users (
                            id, shop_id, full_name, email, phone, password_hash, role,
                            is_active, mobile_verified, mobile_verified_at,
                            email_verified, email_verified_at,
                            two_factor_enabled, last_login_at, created_at, updated_at
                        )
                        SELECT
                            id, shop_id, full_name, email, phone, password_hash, role,
                            is_active, 1, created_at, 1, created_at,
                            0, last_login_at, created_at, updated_at
                        FROM users_legacy
                        """
                    )
                )
                db.session.execute(text("DROP TABLE users_legacy"))
                db.session.commit()
                db.session.execute(text("PRAGMA foreign_keys=ON"))
                db.session.commit()

            from models.user import PasswordResetToken, UserSession

            password_reset_fk = db.session.execute(
                text("PRAGMA foreign_key_list(password_reset_tokens)")
            ).fetchall()
            user_session_fk = db.session.execute(
                text("PRAGMA foreign_key_list(user_sessions)")
            ).fetchall()
            needs_fk_repair = any(
                row[2] != "users"
                for row in password_reset_fk + user_session_fk
            )
            if needs_fk_repair:
                db.session.execute(text("PRAGMA foreign_keys=OFF"))
                db.session.commit()
                db.session.execute(
                    text("ALTER TABLE password_reset_tokens RENAME TO password_reset_tokens_legacy")
                )
                db.session.execute(text("DROP INDEX IF EXISTS ix_password_reset_tokens_token"))
                db.session.execute(
                    text("DROP INDEX IF EXISTS ix_password_reset_tokens_user_id")
                )
                db.session.commit()
                PasswordResetToken.__table__.create(bind=db.engine)
                db.session.execute(
                    text(
                        """
                        INSERT INTO password_reset_tokens (
                            id, user_id, token, expires_at, used_at, created_at
                        )
                        SELECT id, user_id, token, expires_at, used_at, created_at
                        FROM password_reset_tokens_legacy
                        """
                    )
                )
                db.session.execute(text("DROP TABLE password_reset_tokens_legacy"))

                db.session.execute(text("ALTER TABLE user_sessions RENAME TO user_sessions_legacy"))
                db.session.execute(text("DROP INDEX IF EXISTS ix_user_sessions_session_id"))
                db.session.execute(text("DROP INDEX IF EXISTS ix_user_sessions_user_id"))
                db.session.commit()
                UserSession.__table__.create(bind=db.engine)
                db.session.execute(
                    text(
                        """
                        INSERT INTO user_sessions (
                            id, user_id, session_id, device_name, browser, ip_address,
                            last_active_at, expires_at, revoked_at, created_at
                        )
                        SELECT
                            id, user_id, session_id, device_name, browser, ip_address,
                            last_active_at, expires_at, revoked_at, created_at
                        FROM user_sessions_legacy
                        """
                    )
                )
                db.session.execute(text("DROP TABLE user_sessions_legacy"))
                db.session.commit()
                db.session.execute(text("PRAGMA foreign_keys=ON"))
                db.session.commit()
            db.session.commit()

        # Backfill the customer ledger from existing finalized invoices and payments.
        # transaction_key constraints prevent duplicate backfill entries on restarts.
        from models.billing import Invoice, Payment
        from models.customer import Customer
        from models.ledger import CustomerLedger

        running_balances = {}
        invoices = Invoice.query.filter_by(status=Invoice.STATUS_FINALIZED).order_by(Invoice.invoice_date.asc(), Invoice.id.asc()).all()
        for invoice in invoices:
            key = f"backfill-invoice-debit-{invoice.id}"
            if not CustomerLedger.query.filter_by(shop_id=invoice.shop_id, transaction_key=key).first():
                amount = Decimal(str(invoice.grand_total or 0)).quantize(Decimal("0.01"))
                running = running_balances.get((invoice.shop_id, invoice.customer_id), Decimal("0"))
                running += amount
                db.session.add(CustomerLedger(
                    shop_id=invoice.shop_id,
                    customer_id=invoice.customer_id,
                    invoice_id=invoice.id,
                    ledger_id=f"LED-BACKFILL-{invoice.id}",
                    transaction_key=key,
                    transaction_date=invoice.invoice_date,
                    entry_type="debit",
                    description=f"Invoice {invoice.invoice_number}",
                    invoice_number=invoice.invoice_number,
                    payment_method="invoice",
                    debit_amount=amount,
                    credit_amount=Decimal("0"),
                    balance_after=running,
                ))
                running_balances[(invoice.shop_id, invoice.customer_id)] = running

                if not getattr(invoice, "previous_outstanding", None):
                    invoice.previous_outstanding = Decimal("0")
                invoice.current_invoice_outstanding = Decimal(str(invoice.balance_due or 0)).quantize(Decimal("0.01"))

            for payment in Payment.query.filter_by(invoice_id=invoice.id).order_by(Payment.paid_at.asc()).all():
                pay_key = f"backfill-invoice-payment-{payment.id}"
                if not CustomerLedger.query.filter_by(shop_id=payment.shop_id, transaction_key=pay_key).first():
                    amount = Decimal(str(payment.amount or 0)).quantize(Decimal("0.01"))
                    running = running_balances.get((payment.shop_id, payment.customer_id), Decimal("0"))
                    running = max(Decimal("0"), running - amount)
                    db.session.add(CustomerLedger(
                        shop_id=payment.shop_id,
                        customer_id=payment.customer_id,
                        invoice_id=payment.invoice_id,
                        ledger_id=f"LED-BACKFILL-PAY-{payment.id}",
                        transaction_key=pay_key,
                        transaction_date=payment.paid_at.date(),
                        entry_type="credit",
                        description=f"Payment for {invoice.invoice_number}",
                        invoice_number=invoice.invoice_number,
                        payment_method=payment.payment_method,
                        reference_number=payment.reference_number,
                        debit_amount=Decimal("0"),
                        credit_amount=amount,
                        balance_after=running,
                        created_by_user_id=payment.recorded_by_user_id,
                    ))
                    running_balances[(payment.shop_id, payment.customer_id)] = running

        for (shop_id, customer_id), balance in running_balances.items():
            customer = db.session.get(Customer, customer_id)
            if customer:
                customer.outstanding_balance = balance

        db.session.flush()
        for invoice in invoices:
            customer = db.session.get(Customer, invoice.customer_id)
            if customer:
                invoice.total_customer_outstanding = Decimal(str(customer.outstanding_balance or 0)).quantize(Decimal("0.01"))
        db.session.commit()

    @app.cli.command("seed")
    def seed_command():
        """Seed sample multi-shop data for development and testing."""
        from seed import seed_demo_data

        seed_demo_data()
        print("SmartBill development demo data seeded successfully.")

    return app


app = create_app()

if __name__ == "__main__":
    import os

    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", "5050")),
        debug=app.config["ENV"] != "production",
    )
