from flask import request
from extensions import db
from models.shop import AuditLog


def log_action(
    shop_id: int,
    user_id: int | None,
    action: str,
    entity_type: str,
    entity_id: int | None = None,
    details: str = "",
) -> None:
    """Persist an audit trail entry for critical shop actions."""
    ip_addr = ""
    try:
        ip_addr = (request.headers.get("X-Forwarded-For") or request.remote_addr or "")[:64]
    except RuntimeError:
        ip_addr = ""

    entry = AuditLog(
        shop_id=shop_id,
        user_id=user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=details[:2000],
        ip_address=ip_addr,
    )
    db.session.add(entry)
