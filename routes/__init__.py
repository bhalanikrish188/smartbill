from routes.auth import auth_bp
from routes.dashboard import dashboard_bp
from routes.products import products_bp
from routes.customers import customers_bp
from routes.billing import billing_bp
from routes.invoices import invoices_bp
from routes.integrations import integrations_bp
from routes.reports import reports_bp
from routes.settings import settings_bp
from routes.karigar import karigar_bp
from routes.warranty import warranty_bp
from routes.returns import returns_bp
from routes.staff import staff_bp
from routes.ledger import ledger_bp
from routes.offers import offers_bp
from routes.account import account_bp
from routes.sync import sync_bp
from routes.purchases import purchases_bp
from routes.expenses import expenses_bp
from routes.api_integrations import api_integrations_bp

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
    karigar_bp,
    warranty_bp,
    returns_bp,
    staff_bp,
    ledger_bp,
    offers_bp,
    account_bp,
    sync_bp,
    purchases_bp,
    expenses_bp,
    api_integrations_bp,
]
