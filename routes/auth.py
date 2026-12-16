import secrets
import smtplib
from email.message import EmailMessage
from urllib.parse import urlparse
from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from config import INDIAN_STATES, STATE_CODE_TO_NAME
from extensions import db
from models.catalog import Category
from models.shop import Shop, ShopSettings, utcnow
from models.user import PasswordResetToken, User
from services.audit_service import log_action
from services.email_service import is_smtp_configured

auth_bp = Blueprint("auth", __name__)


def _is_safe_next(target: str | None) -> bool:
    if not target:
        return False
    ref = urlparse(request.host_url)
    test = urlparse(target)
    return (not test.netloc and test.path.startswith("/")) or (
        test.scheme in ("http", "https") and ref.netloc == test.netloc
    )


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        remember = bool(request.form.get("remember"))

        user = User.query.filter_by(email=email).first()
        if not user or not user.check_password(password):
            flash("Invalid email or password.", "danger")
            return render_template("auth/login.html", email=email), 401

        if not user.is_active:
            flash("Your employee account is deactivated. Contact your shop owner.", "danger")
            return render_template("auth/login.html", email=email), 403

        if not user.shop or not user.shop.is_active:
            flash("This shop account is currently inactive.", "danger")
            return render_template("auth/login.html", email=email), 403

        user.last_login_at = utcnow()
        log_action(user.shop_id, user.id, "user_login", "user", user.id, f"Role: {user.role}")
        db.session.commit()

        login_user(user, remember=remember)
        flash(f"Welcome back, {user.full_name}!", "success")

        next_page = request.args.get("next") or request.form.get("next")
        if _is_safe_next(next_page):
            return redirect(next_page)
        return redirect(url_for("dashboard.index"))

    return render_template("auth/login.html")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    if request.method == "POST":
        shop_name = (request.form.get("shop_name") or "").strip()
        owner_name = (request.form.get("owner_name") or "").strip()
        business_type = (request.form.get("business_type") or "Retail Store").strip()
        phone = (request.form.get("phone") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        address = (request.form.get("address") or "").strip()
        state_code = (request.form.get("state_code") or "27").strip()
        gstin = (request.form.get("gstin") or "").strip().upper()
        invoice_prefix = (request.form.get("invoice_prefix") or "INV").strip().upper()[:12]
        password = request.form.get("password") or ""
        confirm_password = request.form.get("confirm_password") or ""

        errors = []
        if len(shop_name) < 2:
            errors.append("Shop name is required (at least 2 characters).")
        if len(owner_name) < 2:
            errors.append("Owner name is required.")
        if len(phone) < 8:
            errors.append("Valid mobile number is required.")
        if "@" not in email:
            errors.append("Valid email address is required.")
        if len(password) < 6:
            errors.append("Password must be at least 6 characters long.")
        if password != confirm_password:
            errors.append("Passwords do not match.")
        if User.query.filter_by(email=email).first():
            errors.append("An account with this email already exists.")

        if errors:
            for err in errors:
                flash(err, "danger")
            return render_template(
                "auth/register.html",
                states=INDIAN_STATES,
                form=request.form,
            ), 400

        state_name = STATE_CODE_TO_NAME.get(state_code, "Maharashtra")

        shop = Shop(
            name=shop_name,
            owner_name=owner_name,
            business_type=business_type,
            address=address,
            state=state_name,
            state_code=state_code,
            phone=phone,
            email=email,
            gstin=gstin,
        )
        db.session.add(shop)
        db.session.flush()

        settings = ShopSettings(
            shop_id=shop.id,
            invoice_prefix=invoice_prefix or "INV",
        )
        db.session.add(settings)

        owner = User(
            shop_id=shop.id,
            full_name=owner_name,
            email=email,
            phone=phone,
            role=User.ROLE_OWNER,
            is_active=True,
        )
        owner.set_password(password)
        db.session.add(owner)

        for cat_name in ("General", "Electronics", "Groceries", "Services"):
            db.session.add(Category(shop_id=shop.id, name=cat_name))

        db.session.flush()
        log_action(shop.id, owner.id, "shop_registered", "shop", shop.id, f"Registered shop: {shop.name}")
        db.session.commit()

        login_user(owner)
        flash(f"Shop '{shop.name}' created successfully! Configure your profile anytime in Settings.", "success")
        return redirect(url_for("dashboard.index"))

    return render_template("auth/register.html", states=INDIAN_STATES, form={})


@auth_bp.route("/logout", methods=["POST", "GET"])
@login_required
def logout():
    log_action(current_user.shop_id, current_user.id, "user_logout", "user", current_user.id)
    db.session.commit()
    logout_user()
    flash("You have been signed out.", "info")
    return redirect(url_for("auth.login"))


@auth_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    reset_link_preview = None
    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        user = User.query.filter_by(email=email, is_active=True).first()
        if user:
            raw_token = secrets.token_urlsafe(32)
            prt = PasswordResetToken.create_for_user(user.id, raw_token, ttl_minutes=30)
            db.session.add(prt)
            log_action(user.shop_id, user.id, "password_reset_requested", "user", user.id)
            db.session.commit()

            reset_url = url_for("auth.reset_password", token=raw_token, _external=True)
            if is_smtp_configured():
                try:
                    cfg = current_app.config
                    msg = EmailMessage()
                    msg["Subject"] = "SmartBill Password Reset"
                    msg["From"] = cfg.get("MAIL_DEFAULT_SENDER") or cfg["MAIL_USERNAME"]
                    msg["To"] = user.email
                    msg.set_content(
                        f"Hello {user.full_name},\n\n"
                        f"Use this link within 30 minutes to reset your SmartBill password:\n{reset_url}\n\n"
                        "If you did not request this, please ignore this email."
                    )
                    if cfg.get("MAIL_USE_SSL"):
                        with smtplib.SMTP_SSL(cfg["MAIL_SERVER"], int(cfg["MAIL_PORT"]), timeout=15) as smtp:
                            smtp.login(cfg["MAIL_USERNAME"], cfg["MAIL_PASSWORD"])
                            smtp.send_message(msg)
                    else:
                        with smtplib.SMTP(cfg["MAIL_SERVER"], int(cfg["MAIL_PORT"]), timeout=15) as smtp:
                            if cfg.get("MAIL_USE_TLS"):
                                smtp.starttls()
                            smtp.login(cfg["MAIL_USERNAME"], cfg["MAIL_PASSWORD"])
                            smtp.send_message(msg)
                    flash("Password reset instructions have been emailed to you.", "success")
                except Exception as exc:
                    flash(f"Could not send reset email ({exc}).", "warning")
            else:
                if current_app.debug or current_app.testing or current_app.config.get("ENV") == "development":
                    reset_link_preview = reset_url
                flash(
                    "SMTP is not configured on this server. A local development reset link is shown below.",
                    "info",
                )
        else:
            flash("If an active account matches that email, a reset link has been generated.", "info")

    return render_template("auth/forgot_password.html", reset_link_preview=reset_link_preview)


@auth_bp.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token: str):
    prt = PasswordResetToken.query.filter_by(token=token).first()
    if not prt or not prt.is_valid:
        flash("This password reset link is invalid or has expired.", "danger")
        return redirect(url_for("auth.forgot_password"))

    if request.method == "POST":
        password = request.form.get("password") or ""
        confirm = request.form.get("confirm_password") or ""
        if len(password) < 6:
            flash("Password must be at least 6 characters.", "danger")
            return render_template("auth/reset_password.html", token=token), 400
        if password != confirm:
            flash("Passwords do not match.", "danger")
            return render_template("auth/reset_password.html", token=token), 400

        prt.user.set_password(password)
        prt.used_at = utcnow()
        log_action(prt.user.shop_id, prt.user.id, "password_reset_completed", "user", prt.user.id)
        db.session.commit()
        flash("Your password has been updated. Please sign in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/reset_password.html", token=token)
