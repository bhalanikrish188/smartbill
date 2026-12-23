from flask import Blueprint, flash, redirect, render_template, url_for
from flask_login import current_user

from extensions import db
from models.shop import IntegrationState, utcnow
from models.user import User
from services.audit_service import log_action
from services.integration_service import (
    SERVICE_DEFINITIONS,
    service_status,
    test_service,
)
from services.tenant import current_shop_id, role_required

api_integrations_bp = Blueprint(
    "api_integrations", __name__, url_prefix="/settings/api-integrations"
)


@api_integrations_bp.route("")
@role_required(User.ROLE_OWNER)
def index():
    shop_id = current_shop_id()
    services = [service_status(shop_id, item) for item in SERVICE_DEFINITIONS]
    return render_template("settings/api_integrations.html", services=services)


@api_integrations_bp.route("/<string:service_key>/test", methods=["POST"])
@role_required(User.ROLE_OWNER)
def test_connection(service_key: str):
    shop_id = current_shop_id()
    status, message = test_service(shop_id, service_key)
    log_action(
        shop_id,
        current_user.id,
        "integration_tested",
        "integration",
        None,
        f"{service_key}: {status}",
    )
    db.session.commit()
    flash(message, "success" if status == "connected" else "danger")
    return redirect(url_for("api_integrations.index"))


@api_integrations_bp.route("/<string:service_key>/disconnect", methods=["POST"])
@role_required(User.ROLE_OWNER)
def disconnect(service_key: str):
    definition = next(
        (item for item in SERVICE_DEFINITIONS if item["key"] == service_key), None
    )
    if not definition:
        flash("Unknown integration.", "danger")
        return redirect(url_for("api_integrations.index"))
    state = IntegrationState.query.filter_by(
        shop_id=current_shop_id(), service_key=service_key
    ).first()
    if not state:
        state = IntegrationState(
            shop_id=current_shop_id(),
            service_key=service_key,
            provider=definition["provider"],
        )
        db.session.add(state)
    state.enabled = False
    state.status = "not_configured"
    state.last_error = "Disconnected by shop owner."
    state.updated_at = utcnow()
    log_action(
        current_shop_id(),
        current_user.id,
        "integration_disconnected",
        "integration",
        None,
        service_key,
    )
    db.session.commit()
    flash(f"{definition['provider']} disconnected.", "success")
    return redirect(url_for("api_integrations.index"))
