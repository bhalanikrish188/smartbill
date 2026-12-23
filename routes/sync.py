from flask import Blueprint, jsonify
from flask_login import login_required
from models.shop import ShopSyncState
from services.tenant import current_shop_id

sync_bp = Blueprint("sync", __name__, url_prefix="/api/sync")


@sync_bp.route("/status")
@login_required
def status():
    shop_id = current_shop_id()
    state = ShopSyncState.query.filter_by(shop_id=shop_id).first()
    return jsonify(
        {
            "shop_id": shop_id,
            "revision": state.revision if state else 0,
        }
    )
