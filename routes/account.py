import json

from flask import Blueprint, flash, redirect, render_template, request, send_file, session, url_for
from flask_login import current_user, login_required, logout_user
from extensions import db
from models.shop import BackupSnapshot, utcnow
from models.user import User, UserSession
from services.audit_service import log_action
from services.backup_service import create_backup_file, decrypt_backup, restore_shop_payload
from services.tenant import role_required

account_bp = Blueprint("account", __name__, url_prefix="/account")


@account_bp.route("")
@login_required
def index():
    return render_template("account/index.html")


@account_bp.route("/devices")
@login_required
def devices():
    rows = (
        UserSession.query.filter_by(user_id=current_user.id)
        .order_by(UserSession.last_active_at.desc())
        .all()
    )
    current_session_id = session.get("_smartbill_session_id")
    return render_template(
        "account/devices.html",
        sessions=rows,
        current_session_id=current_session_id,
    )


@account_bp.route("/devices/<int:session_id>/revoke", methods=["POST"])
@login_required
def revoke_device(session_id: int):
    server_session = UserSession.query.filter_by(
        id=session_id, user_id=current_user.id, revoked_at=None
    ).first()
    if not server_session:
        flash("Device session was not found.", "danger")
        return redirect(url_for("account.devices"))
    server_session.revoked_at = utcnow()
    log_action(
        current_user.shop_id,
        current_user.id,
        "device_session_revoked",
        "user_session",
        server_session.id,
    )
    db.session.commit()
    flash("The selected device has been signed out.", "success")
    return redirect(url_for("account.devices"))


@account_bp.route("/devices/logout-all", methods=["POST"])
@login_required
def logout_all():
    for server_session in UserSession.query.filter_by(
        user_id=current_user.id, revoked_at=None
    ).all():
        server_session.revoked_at = utcnow()
    log_action(current_user.shop_id, current_user.id, "logout_all_devices", "user", current_user.id)
    db.session.commit()
    logout_user()
    session.clear()
    flash("You have been signed out from all devices.", "success")
    return redirect(url_for("auth.login"))


@account_bp.route("/security", methods=["GET", "POST"])
@login_required
def security():
    if request.method == "POST":
        current_user.two_factor_enabled = bool(request.form.get("two_factor_enabled"))
        log_action(
            current_user.shop_id,
            current_user.id,
            "security_settings_updated",
            "user",
            current_user.id,
        )
        db.session.commit()
        flash("Security settings updated.", "success")
    return render_template("account/security.html")


@account_bp.route("/backup/download")
@login_required
@role_required(User.ROLE_OWNER)
def download_backup():
    path, payload = create_backup_file(current_user.shop_id)
    snapshot = BackupSnapshot(
        shop_id=current_user.shop_id,
        file_path=str(path),
        revision=payload["revision"],
        size_bytes=path.stat().st_size,
    )
    db.session.add(snapshot)
    db.session.flush()
    log_action(
        current_user.shop_id,
        current_user.id,
        "manual_backup_created",
        "backup",
        snapshot.id,
    )
    db.session.commit()
    return send_file(path, as_attachment=True, download_name=path.name)


@account_bp.route("/backup/restore", methods=["POST"])
@login_required
@role_required(User.ROLE_OWNER)
def restore_backup():
    upload = request.files.get("backup_file")
    if not upload:
        flash("Choose a SmartBill backup file.", "danger")
        return redirect(url_for("account.index"))
    try:
        payload = decrypt_backup(upload.read())
        restored = restore_shop_payload(payload, current_user.shop_id)
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
        flash(str(exc), "danger")
        return redirect(url_for("account.index"))
    log_action(
        current_user.shop_id,
        current_user.id,
        "backup_restored",
        "backup",
        None,
        f"Rows restored: {restored}",
    )
    db.session.commit()
    flash(f"Backup restore completed. {restored} missing records were restored.", "success")
    return redirect(url_for("account.index"))
