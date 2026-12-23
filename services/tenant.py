import os
import uuid
from functools import wraps
from pathlib import Path
from flask import abort, current_app, flash, jsonify, redirect, request, url_for
from flask_login import current_user, login_required
from PIL import Image
from sqlalchemy import text
from werkzeug.utils import secure_filename
from extensions import db


def current_shop_id() -> int:
    """Strictly derive active tenant shop_id from authenticated user."""
    if not current_user or not current_user.is_authenticated:
        abort(401)
    return int(current_user.shop_id)


def set_database_shop_context(shop_id: int) -> None:
    """Set a transaction-local PostgreSQL tenant context for RLS policies."""
    if db.engine.dialect.name != "postgresql":
        return
    db.session.execute(
        text("SELECT set_config('app.current_shop_id', :shop_id, true)"),
        {"shop_id": str(int(shop_id))},
    )


def get_shop_record_or_404(model, record_id: int):
    """Fetch a tenant-owned record strictly scoped to the logged-in user's shop."""
    record = db.session.query(model).filter_by(id=record_id, shop_id=current_shop_id()).first()
    if not record:
        abort(404)
    return record


def role_required(*roles: str):
    """Restrict access to users whose role is in `roles`."""

    def decorator(fn):
        @wraps(fn)
        @login_required
        def wrapper(*args, **kwargs):
            if not current_user.is_active or not current_user.shop.is_active:
                abort(403)
            allowed_roles = set(roles)
            if current_user.role == "staff" and "cashier" in allowed_roles:
                allowed_roles.add("staff")
            if current_user.role not in allowed_roles:
                if request.is_json or request.path.startswith("/api/"):
                    return jsonify({"error": "Insufficient permissions for this action."}), 403
                flash("You do not have permission to access that section.", "danger")
                return redirect(url_for("dashboard.index"))
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def save_shop_upload(file_storage, shop_id: int, prefix: str) -> str:
    """Validate, sanitize, and store an uploaded shop image (logo/signature). Returns relative path."""
    if not file_storage or not file_storage.filename:
        return ""

    filename = secure_filename(file_storage.filename)
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    allowed = current_app.config.get("ALLOWED_IMAGE_EXTENSIONS", {"png", "jpg", "jpeg", "webp"})
    if ext not in allowed:
        raise ValueError("Unsupported image format. Allowed: PNG, JPG, JPEG, WEBP.")

    # Verify actual image bytes with Pillow before saving
    file_storage.stream.seek(0)
    try:
        img = Image.open(file_storage.stream)
        img.verify()
    except Exception as exc:
        raise ValueError("Uploaded file is not a valid image.") from exc
    finally:
        file_storage.stream.seek(0)

    upload_root = Path(current_app.config["UPLOAD_FOLDER"])
    shop_dir = upload_root / f"shop_{shop_id}"
    shop_dir.mkdir(parents=True, exist_ok=True)

    unique_name = f"{prefix}_{uuid.uuid4().hex[:12]}.{ext}"
    dest = shop_dir / unique_name
    file_storage.save(str(dest))
    return f"shop_{shop_id}/{unique_name}"
