from datetime import timedelta
import secrets
from sqlalchemy import or_
from flask import session
from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash
from extensions import db, login_manager
from models.shop import utcnow


class User(UserMixin, db.Model):
    __tablename__ = "users"
    __table_args__ = (
        db.UniqueConstraint("email", name="uq_users_email"),
        db.UniqueConstraint("phone", name="uq_users_phone"),
        db.Index("ix_users_shop_role", "shop_id", "role"),
    )

    ROLE_OWNER = "owner"
    ROLE_MANAGER = "manager"
    ROLE_STAFF = "staff"
    ROLE_CASHIER = "cashier"
    VALID_ROLES = (ROLE_OWNER, ROLE_MANAGER, ROLE_STAFF, ROLE_CASHIER)

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(
        db.Integer, db.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True
    )
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(150), nullable=True, index=True)
    phone = db.Column(db.String(20), nullable=False, default="")
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default=ROLE_CASHIER)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    mobile_verified = db.Column(db.Boolean, nullable=False, default=False)
    mobile_verified_at = db.Column(db.DateTime, nullable=True)
    email_verified = db.Column(db.Boolean, nullable=False, default=False)
    email_verified_at = db.Column(db.DateTime, nullable=True)
    two_factor_enabled = db.Column(db.Boolean, nullable=False, default=False)
    last_login_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    def set_password(self, raw_password: str) -> None:
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        return check_password_hash(self.password_hash, raw_password)

    @property
    def is_owner(self) -> bool:
        return self.role == self.ROLE_OWNER

    @property
    def is_manager_or_above(self) -> bool:
        return self.role in (self.ROLE_OWNER, self.ROLE_MANAGER)

    def has_role(self, *roles: str) -> bool:
        return self.role in roles

    @classmethod
    def find_by_login(cls, identity: str):
        identity = (identity or "").strip().lower()
        if not identity:
            return None
        return cls.query.filter(or_(cls.email == identity, cls.phone == identity)).first()


class PendingRegistration(db.Model):
    __tablename__ = "pending_registrations"

    id = db.Column(db.Integer, primary_key=True)
    mobile = db.Column(db.String(20), nullable=False, unique=True, index=True)
    full_name = db.Column(db.String(120), nullable=False)
    shop_name = db.Column(db.String(160), nullable=False)
    business_type = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(150), nullable=True)
    address = db.Column(db.Text, nullable=False, default="")
    state_code = db.Column(db.String(4), nullable=False)
    gstin = db.Column(db.String(20), nullable=False, default="")
    invoice_prefix = db.Column(db.String(12), nullable=False, default="INV")
    password_hash = db.Column(db.String(255), nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    @classmethod
    def create_for(cls, mobile: str, password_hash: str, ttl_minutes: int = 15):
        return cls(
            mobile=mobile,
            password_hash=password_hash,
            expires_at=utcnow() + timedelta(minutes=ttl_minutes),
        )


class OtpChallenge(db.Model):
    __tablename__ = "otp_challenges"

    PURPOSE_REGISTER = "register"
    PURPOSE_RESET = "reset"
    PURPOSE_LOGIN = "login"
    VALID_PURPOSES = (PURPOSE_REGISTER, PURPOSE_RESET, PURPOSE_LOGIN)

    id = db.Column(db.Integer, primary_key=True)
    mobile = db.Column(db.String(20), nullable=False, index=True)
    purpose = db.Column(db.String(20), nullable=False)
    otp_hash = db.Column(db.String(64), nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    resend_available_at = db.Column(db.DateTime, nullable=False)
    attempts = db.Column(db.Integer, nullable=False, default=0)
    send_count = db.Column(db.Integer, nullable=False, default=1)
    window_started_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    consumed_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    __table_args__ = (
        db.UniqueConstraint("mobile", "purpose", name="uq_otp_mobile_purpose"),
        db.Index("ix_otp_mobile_purpose", "mobile", "purpose"),
    )

    @property
    def is_expired(self) -> bool:
        return self.expires_at <= utcnow()

    @property
    def is_consumed(self) -> bool:
        return self.consumed_at is not None


class UserSession(db.Model):
    __tablename__ = "user_sessions"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    session_id = db.Column(db.String(64), nullable=False, unique=True, index=True)
    device_name = db.Column(db.String(100), nullable=False, default="")
    browser = db.Column(db.String(100), nullable=False, default="")
    ip_address = db.Column(db.String(64), nullable=False, default="")
    last_active_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    expires_at = db.Column(db.DateTime, nullable=False)
    revoked_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    user = db.relationship("User", foreign_keys=[user_id])

    @classmethod
    def create_for(cls, user_id: int, ttl_seconds: int, **metadata):
        return cls(
            user_id=user_id,
            session_id=secrets.token_urlsafe(48),
            expires_at=utcnow() + timedelta(seconds=ttl_seconds),
            **metadata,
        )

    @property
    def is_active(self) -> bool:
        return self.revoked_at is None and self.expires_at > utcnow()


class PasswordResetToken(db.Model):
    __tablename__ = "password_reset_tokens"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    token = db.Column(db.String(128), nullable=False, unique=True, index=True)
    expires_at = db.Column(db.DateTime, nullable=False)
    used_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    user = db.relationship("User", foreign_keys=[user_id])

    @classmethod
    def create_for_user(cls, user_id: int, token: str, ttl_minutes: int = 30):
        return cls(
            user_id=user_id,
            token=token,
            expires_at=utcnow() + timedelta(minutes=ttl_minutes),
        )

    @property
    def is_valid(self) -> bool:
        return self.used_at is None and self.expires_at > utcnow()


class EmailVerificationToken(db.Model):
    __tablename__ = "email_verification_tokens"
    __table_args__ = (
        db.Index("ix_email_verification_tokens_user", "user_id"),
        db.Index("ix_email_verification_tokens_token", "token", unique=True),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    token = db.Column(db.String(128), nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    used_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    user = db.relationship("User", foreign_keys=[user_id])

    @classmethod
    def create_for_user(cls, user_id: int, token: str, ttl_minutes: int = 60):
        return cls(
            user_id=user_id,
            token=token,
            expires_at=utcnow() + timedelta(minutes=ttl_minutes),
        )

    @property
    def is_valid(self) -> bool:
        return self.used_at is None and self.expires_at > utcnow()


@login_manager.user_loader
def load_user(user_id: str):
    if not user_id or not user_id.isdigit():
        return None
    session_id = session.get("_smartbill_session_id")
    if not session_id:
        return None
    if db.engine.dialect.name == "postgresql":
        from sqlalchemy import text

        db.session.execute(
            text("SELECT smartbill_set_auth_context(:session_id)"),
            {"session_id": session_id},
        )
    server_session = UserSession.query.filter_by(session_id=session_id, revoked_at=None).first()
    if not server_session or not server_session.is_active:
        return None
    user = db.session.get(User, int(user_id))
    if user and user.is_active and user.shop and user.shop.is_active:
        return user
    return None
