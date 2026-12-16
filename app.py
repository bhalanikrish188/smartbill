from pathlib import Path
from flask import Flask, jsonify, render_template, request
from flask_wtf.csrf import CSRFError
from config import Config
from extensions import csrf, db, login_manager
from routes import ALL_BLUEPRINTS


def create_app(config_class=Config) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_class)

    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)
    Path(app.config["GENERATED_INVOICES_FOLDER"]).mkdir(parents=True, exist_ok=True)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    # Import models so SQLAlchemy metadata is registered
    import models  # noqa: F401

    for bp in ALL_BLUEPRINTS:
        app.register_blueprint(bp)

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

    @app.cli.command("seed")
    def seed_command():
        """Seed sample multi-shop data for development and testing."""
        from seed import seed_demo_data

        seed_demo_data()
        print("SmartBill development demo data seeded successfully.")

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5050, debug=True)
