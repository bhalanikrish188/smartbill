from routes.auth import auth_bp
from routes.dashboard import dashboard_bp
from routes.products import products_bp
from routes.customers import customers_bp
from routes.billing import billing_bp
from routes.invoices import invoices_bp
from routes.integrations import integrations_bp
from routes.reports import reports_bp
from routes.settings import settings_bp

ALL_BLUEPRINTS = [
    auth_bp,
    dashboard_bp,
    products_bp,
    customers_bp,
    billing_bp,
    invoices_bp,
    integrations_bp,
    reports_bp,
    settings_bp,
]
