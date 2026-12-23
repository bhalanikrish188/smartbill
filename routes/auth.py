import secrets
import smtplib
from email.message import EmailMessage
from datetime import timedelta
from urllib.parse import urlparse
from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user
from werkzeug.security import generate_password_hash
from config import INDIAN_STATES, STATE_CODE_TO_NAME
from extensions import db
from models.catalog import Category
from models.shop import Shop, ShopSettings, utcnow
from models.user import (
    OtpChallenge,
    EmailVerificationToken,
    PasswordResetToken,
    PendingRegistration,
    User,
    UserSession,
)
from services.email_service import send_email_verification
from services.audit_service import log_action
from services.email_service import is_smtp_configured
from services.sms_service import (
    generate_otp,
    hash_otp,
    is_valid_indian_mobile,
    normalize_mobile,
    send_sms,
    verify_otp_hash,
)
from services.tenant import set_database_shop_context

auth_bp = Blueprint("auth", __name__)


class OtpError(Exception):
    pass


def _start_server_session(user: User, remember: bool = False) -> None:
    ttl = current_app.config["SESSION_ABSOLUTE_SECONDS"]
    server_session = UserSession.create_for(
        user.id,
        ttl_seconds=ttl,
        device_name=request.user_agent.platform or "Unknown device",
        browser=request.user_agent.browser or "Unknown browser",
        ip_address=request.remote_addr or "",
    )
    db.session.add(server_session)
    db.session.flush()
    session["_smartbill_session_id"] = server_session.session_id
    session.permanent = remember
    login_user(user, remember=remember)


def _send_otp(mobile: str, purpose: str) -> OtpChallenge:
    now = utcnow()
    challenge = OtpChallenge.query.filter_by(mobile=mobile, purpose=purpose).first()
    if challenge:
        if challenge.resend_available_at > now:
            raise OtpError("Please wait before requesting another OTP.")
        if challenge.window_started_at + timedelta(hours=1) < now:
            challenge.window_started_at = now
            challenge.send_count = 0
        if challenge.send_count >= current_app.config["OTP_HOUR_LIMIT"]:
            raise OtpError("OTP request limit reached. Please try again later.")
        challenge.send_count += 1
    else:
        challenge = OtpChallenge(
            mobile=mobile,
            purpose=purpose,
            send_count=1,
            window_started_at=now,
        )
        db.session.add(challenge)

    otp = generate_otp()
    challenge.otp_hash = hash_otp(otp)
    challenge.expires_at = now + timedelta(seconds=current_app.config["OTP_TTL_SECONDS"])
    challenge.resend_available_at = now + timedelta(seconds=current_app.config["OTP_RESEND_SECONDS"])
    challenge.attempts = 0
    challenge.consumed_at = None
    challenge.updated_at = now

    try:
        send_sms(mobile, f"Your SmartBill OTP is {otp}. It expires in 5 minutes.")
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
    return challenge


def _verify_otp(mobile: str, purpose: str, otp: str) -> OtpChallenge:
    challenge = OtpChallenge.query.filter_by(mobile=mobile, purpose=purpose).first()
    if not challenge or challenge.is_consumed:
        raise OtpError("Invalid OTP.")
    if challenge.is_expired:
        raise OtpError("OTP Expired.")
    if challenge.attempts >= current_app.config["OTP_MAX_ATTEMPTS"]:
        raise OtpError("Too many incorrect OTP attempts.")
    if not verify_otp_hash(otp, challenge.otp_hash):
        challenge.attempts += 1
        db.session.commit()
        raise OtpError("Invalid OTP.")
    challenge.consumed_at = utcnow()
    db.session.commit()
    return challenge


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
        identity = (request.form.get("email") or request.form.get("identity") or "").strip().lower()
        password = request.form.get("password") or ""
        remember = bool(request.form.get("remember"))

        login_identity = normalize_mobile(identity) if identity.isdigit() else identity
        user = User.find_by_login(login_identity)
        if not user or not user.check_password(password):
            flash("Invalid email or password.", "danger")
            return render_template("auth/login.html", email=identity), 401

        if not user.is_active:
            flash("Your employee account is deactivated. Contact your shop owner.", "danger")
            return render_template("auth/login.html", email=identity), 403

        if not user.shop or not user.shop.is_active:
            flash("This shop account is currently inactive.", "danger")
            return render_template("auth/login.html", email=identity), 403

        if not user.mobile_verified:
            flash("Your mobile number is not verified.", "danger")
            return render_template("auth/login.html", email=identity), 403

        if user.two_factor_enabled:
            session["two_factor_user_id"] = user.id
            try:
                _send_otp(user.phone, OtpChallenge.PURPOSE_LOGIN)
            except OtpError as exc:
                flash(str(exc), "warning")
                return render_template("auth/login.html", email=identity), 429
            except RuntimeError:
                flash("Could not send OTP. Please try again later.", "danger")
                return render_template("auth/login.html", email=identity), 503
            flash("OTP Sent Successfully.", "success")
            return render_template("auth/verify_otp.html", mobile=user.phone, purpose="login")

        user.last_login_at = utcnow()
        log_action(user.shop_id, user.id, "user_login", "user", user.id, f"Role: {user.role}")
        db.session.commit()

        _start_server_session(user, remember=remember)
        db.session.commit()
        flash(f"Welcome back, {user.full_name}!", "success")

        next_page = request.args.get("next") or request.form.get("next")
        if _is_safe_next(next_page):
            return redirect(next_page)
        return redirect(url_for("dashboard.index"))

    return render_template("auth/login.html")


@auth_bp.route("/login/verify-otp", methods=["POST"])
def login_verify_otp():
    user = db.session.get(User, session.get("two_factor_user_id"))
    otp = (request.form.get("otp") or "").strip()
    if not user:
        flash("Login session expired.", "danger")
        return redirect(url_for("auth.login"))
    try:
        _verify_otp(user.phone, OtpChallenge.PURPOSE_LOGIN, otp)
    except OtpError as exc:
        flash(str(exc), "danger")
        return render_template("auth/verify_otp.html", mobile=user.phone, purpose="login"), 400

    user.last_login_at = utcnow()
    log_action(user.shop_id, user.id, "user_login", "user", user.id, "Two-step verification")
    db.session.commit()
    _start_server_session(user)
    db.session.commit()
    session.pop("two_factor_user_id", None)
    flash(f"Welcome back, {user.full_name}!", "success")
    return redirect(url_for("dashboard.index"))


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    if request.method == "POST":
        shop_name = (request.form.get("shop_name") or "").strip()
        owner_name = (request.form.get("owner_name") or "").strip()
        business_type = (request.form.get("business_type") or "Retail Store").strip()
        phone = normalize_mobile(request.form.get("phone") or "")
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
        if not is_valid_indian_mobile(phone):
            errors.append("Valid mobile number is required.")
        if email and "@" not in email:
            errors.append("Valid email address is required.")
        if len(password) < 6:
            errors.append("Password must be at least 6 characters long.")
        if password != confirm_password:
            errors.append("Passwords do not match.")
        if User.query.filter_by(phone=phone).first():
            errors.append("Mobile Number Already Registered.")
        if email and User.query.filter_by(email=email).first():
            errors.append("An account with this email already exists.")

        if errors:
            for err in errors:
                flash(err, "danger")
            return render_template(
                "auth/register.html",
                states=INDIAN_STATES,
                form=request.form,
            ), 400

        pending = PendingRegistration.query.filter_by(mobile=phone).first()
        if not pending:
            pending = PendingRegistration(mobile=phone)
            db.session.add(pending)
        pending.full_name = owner_name
        pending.shop_name = shop_name
        pending.business_type = business_type
        pending.email = email or None
        pending.address = address
        pending.state_code = state_code
        pending.gstin = gstin
        pending.invoice_prefix = invoice_prefix or "INV"
        pending.password_hash = generate_password_hash(password)
        pending.expires_at = utcnow() + timedelta(minutes=15)

        try:
            _send_otp(phone, OtpChallenge.PURPOSE_REGISTER)
        except OtpError as exc:
            db.session.rollback()
            flash(str(exc), "warning")
            return render_template("auth/register.html", states=INDIAN_STATES, form=request.form), 429
        except RuntimeError as exc:
            db.session.rollback()
            current_app.logger.error("OTP delivery failed: %s", exc)
            flash("Could not send OTP. Please try again later.", "danger")
            return render_template("auth/register.html", states=INDIAN_STATES, form=request.form), 503

        session["pending_registration_mobile"] = phone
        flash("OTP Sent Successfully.", "success")
        return render_template("auth/verify_otp.html", mobile=phone, purpose="register")

    return render_template("auth/register.html", states=INDIAN_STATES, form={})


@auth_bp.route("/verify-otp", methods=["POST"])
def verify_otp():
    mobile = session.get("pending_registration_mobile")
    otp = (request.form.get("otp") or "").strip()
    pending = PendingRegistration.query.filter_by(mobile=mobile).first()
    if not pending:
        flash("Registration session expired. Please register again.", "danger")
        return redirect(url_for("auth.register"))

    try:
        _verify_otp(mobile, OtpChallenge.PURPOSE_REGISTER, otp)
    except OtpError as exc:
        flash(str(exc), "danger")
        return render_template("auth/verify_otp.html", mobile=mobile, purpose="register"), 400

    if pending.expires_at <= utcnow():
        flash("Registration session expired. Please register again.", "danger")
        return redirect(url_for("auth.register"))

    state_name = STATE_CODE_TO_NAME.get(pending.state_code, "Maharashtra")
    shop = Shop(
        name=pending.shop_name,
        owner_name=pending.full_name,
        business_type=pending.business_type,
        address=pending.address,
        state=state_name,
        state_code=pending.state_code,
        phone=pending.mobile,
        email=pending.email or "",
        gstin=pending.gstin,
    )
    db.session.add(shop)
    db.session.flush()
    set_database_shop_context(shop.id)
    db.session.add(ShopSettings(shop_id=shop.id, invoice_prefix=pending.invoice_prefix))
    owner = User(
        shop_id=shop.id,
        full_name=pending.full_name,
        email=pending.email,
        phone=pending.mobile,
        role=User.ROLE_OWNER,
        is_active=True,
        mobile_verified=True,
        mobile_verified_at=utcnow(),
    )
    owner.password_hash = pending.password_hash
    owner.email_verified = False
    db.session.add(owner)
    for cat_name in ("General", "Electronics", "Groceries", "Services"):
        db.session.add(Category(shop_id=shop.id, name=cat_name))
    db.session.flush()
    log_action(shop.id, owner.id, "shop_registered", "shop", shop.id, f"Registered shop: {shop.name}")
    db.session.delete(pending)
    if owner.email:
        raw_token = secrets.token_urlsafe(32)
        db.session.add(
            EmailVerificationToken.create_for_user(owner.id, raw_token)
        )
        db.session.flush()
        verification_url = url_for(
            "auth.verify_email", token=raw_token, _external=True
        )
        ok, message = send_email_verification(owner.email, verification_url)
        if not ok:
            current_app.logger.warning("Email verification delivery skipped: %s", message)
    db.session.commit()

    _start_server_session(owner)
    db.session.commit()
    session.pop("pending_registration_mobile", None)
    flash("Account Created Successfully.", "success")
    return redirect(url_for("dashboard.index"))


@auth_bp.route("/verify-email/<token>", methods=["GET"])
def verify_email(token: str):
    verification = EmailVerificationToken.query.filter_by(token=token).first()
    if not verification or not verification.is_valid:
        flash("This email verification link is invalid or expired.", "danger")
        return redirect(url_for("auth.login"))
    verification.used_at = utcnow()
    verification.user.email_verified = True
    verification.user.email_verified_at = utcnow()
    log_action(
        verification.user.shop_id,
        verification.user.id,
        "email_verified",
        "user",
        verification.user.id,
    )
    db.session.commit()
    flash("Your email address has been verified.", "success")
    return redirect(url_for("auth.login"))


@auth_bp.route("/resend-otp", methods=["POST"])
def resend_otp():
    mobile = session.get("pending_registration_mobile")
    pending = PendingRegistration.query.filter_by(mobile=mobile).first()
    if not pending:
        flash("Registration session expired. Please register again.", "danger")
        return redirect(url_for("auth.register"))
    try:
        _send_otp(mobile, OtpChallenge.PURPOSE_REGISTER)
    except OtpError as exc:
        flash(str(exc), "warning")
        return render_template("auth/verify_otp.html", mobile=mobile, purpose="register"), 429
    except RuntimeError:
        flash("Could not send OTP. Please try again later.", "danger")
        return render_template("auth/verify_otp.html", mobile=mobile, purpose="register"), 503
    flash("OTP Sent Successfully.", "success")
    return render_template("auth/verify_otp.html", mobile=mobile, purpose="register")


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    server_session = UserSession.query.filter_by(
        session_id=session.get("_smartbill_session_id"), revoked_at=None
    ).first()
    if server_session:
        server_session.revoked_at = utcnow()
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
        identity = (request.form.get("email") or request.form.get("identity") or "").strip().lower()
        if identity.isdigit():
            mobile = normalize_mobile(identity)
            user = User.query.filter_by(phone=mobile, is_active=True).first()
            if user:
                session["password_reset_mobile"] = mobile
                try:
                    _send_otp(mobile, OtpChallenge.PURPOSE_RESET)
                except OtpError as exc:
                    flash(str(exc), "warning")
                    return render_template("auth/forgot_password.html"), 429
                except RuntimeError:
                    flash("Could not send OTP. Please try again later.", "danger")
                    return render_template("auth/forgot_password.html"), 503
                flash("OTP Sent Successfully.", "success")
                return render_template("auth/verify_otp.html", mobile=mobile, purpose="reset")
            flash("If an active account matches that mobile number, an OTP has been sent.", "info")
            return render_template("auth/forgot_password.html")

        email = identity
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


@auth_bp.route("/reset-password/otp", methods=["POST"])
def reset_password_otp():
    mobile = session.get("password_reset_mobile")
    otp = (request.form.get("otp") or "").strip()
    password = request.form.get("password") or ""
    confirm = request.form.get("confirm_password") or ""
    user = User.query.filter_by(phone=mobile, is_active=True).first()
    if not user:
        flash("Password reset session expired.", "danger")
        return redirect(url_for("auth.forgot_password"))
    try:
        _verify_otp(mobile, OtpChallenge.PURPOSE_RESET, otp)
    except OtpError as exc:
        flash(str(exc), "danger")
        return render_template("auth/verify_otp.html", mobile=mobile, purpose="reset"), 400
    if len(password) < 6 or password != confirm:
        flash("Password must be at least 6 characters and passwords must match.", "danger")
        return render_template("auth/verify_otp.html", mobile=mobile, purpose="reset"), 400

    user.set_password(password)
    user.last_login_at = None
    for server_session in UserSession.query.filter_by(user_id=user.id, revoked_at=None).all():
        server_session.revoked_at = utcnow()
    log_action(user.shop_id, user.id, "password_reset_completed", "user", user.id)
    db.session.commit()
    session.pop("password_reset_mobile", None)
    flash("Your password has been updated. Please sign in.", "success")
    return redirect(url_for("auth.login"))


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
