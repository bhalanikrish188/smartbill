# SmartBill API and External Service Integration Report

Audit date: 2026-12-23

## 1. Scope and Safety

This report was generated from the existing SmartBill source. No API key,
password, OTP secret, database credential, service-role key, or payment
credential was invented or stored in source control.

No paid provider was activated or subscribed. Razorpay is listed as requiring
explicit approval because transaction fees apply.

## 2. Existing Integrations Detected

| Service | Provider | Existing integration | Current status |
|---|---|---|---|
| Database | Supabase PostgreSQL / psycopg v3 | Direct SQLAlchemy PostgreSQL URL | Not configured in this environment |
| Mobile OTP | Twilio SMS | Server-side Twilio REST call | Missing credentials |
| Email | SMTP | Server-side SMTP delivery | Missing credentials |
| Email verification | SMTP verification link | Implemented server-side token flow | SMTP required |
| WhatsApp invoice sharing | `wa.me` link | Implemented without API key | Available |
| WhatsApp automated PDF | Meta WhatsApp Cloud API | Server-side media/message API | Missing credentials |
| PDF invoices | ReportLab | Local open-source generation | Available |
| UPI QR | Local QR generation | Implemented using `qrcode` | Requires shop UPI ID |
| Barcode lookup | SmartBill backend | SKU/barcode database lookup | Available |
| Backup | Encrypted local JSON | Server-side Fernet encryption | Requires backup key |
| Real-time sync | Shop revision polling | Server-side polling and reload | Available; no Supabase Realtime |
| Error monitoring | Not integrated | No Sentry client | Not configured |
| Cloud file storage | Not integrated | Local filesystem upload/PDF storage | Not configured |
| Payment gateway | Not integrated | No Razorpay/Stripe request flow | Not configured |

## 3. API & Integration Dashboard

An owner-only dashboard is available at:

```text
/settings/api-integrations
```

It displays:

- provider
- plan
- configuration status
- connection status
- last successful test
- masked required values
- test connection
- provider configuration link
- disconnect
- safe error details

The dashboard does not display full secrets. Credentials are read only from
server-side Flask configuration/environment variables.

## 4. Connection Test Results

| Test | Result |
|---|---|
| Automated test suite | 24 passed |
| Python compile check | Passed |
| PostgreSQL schema generation | Passed |
| Database test on current SQLite test database | Honest failure: Supabase PostgreSQL is not configured |
| SMTP test | Not run against a real server: credentials missing |
| Twilio test | Not run: credentials missing |
| WhatsApp Cloud test | Not run: credentials missing |
| UPI QR generation | Passed using local QR library |
| Email verification token flow | Passed |
| PWA/static integration routes | Passed |

No external API is marked connected without a successful authenticated request.

## 5. Required Environment Variables

### Database

```text
DATABASE_URL=
USE_SQLITE_FALLBACK=false
```

Supabase pooler example:

```text
postgresql://postgres.<project>:<password>@aws-0-<region>.pooler.supabase.com:6543/postgres?sslmode=require
```

### Twilio SMS

```text
SMS_PROVIDER=twilio
SMS_DEV_MODE=false
TWILIO_ACCOUNT_SID=
TWILIO_AUTH_TOKEN=
TWILIO_FROM_NUMBER=
OTP_PEPPER=
```

### SMTP Email

```text
MAIL_SERVER=
MAIL_PORT=587
MAIL_USE_TLS=true
MAIL_USE_SSL=false
MAIL_USERNAME=
MAIL_PASSWORD=
MAIL_DEFAULT_SENDER=
```

### WhatsApp Cloud API

```text
WHATSAPP_API_ENABLED=true
WHATSAPP_API_VERSION=v21.0
WHATSAPP_PHONE_NUMBER_ID=
WHATSAPP_ACCESS_TOKEN=
WHATSAPP_DEFAULT_COUNTRY_CODE=91
```

### Optional Paid Payment Gateway

```text
RAZORPAY_KEY_ID=
RAZORPAY_KEY_SECRET=
```

These are intentionally inactive until explicit approval is given.

### Optional Monitoring

```text
SENTRY_DSN=
```

### Optional Supabase Storage

```text
SUPABASE_URL=
SUPABASE_SERVICE_ROLE_KEY=
```

The service-role key must never be placed in frontend code.

## 6. Provider Registration and Setup

### Supabase PostgreSQL

Provider: https://supabase.com/

1. Create a Supabase project.
2. Open Database Settings and copy the pooler connection URL.
3. Set `DATABASE_URL`.
4. Apply `migrations/schema_postgresql.sql`.
5. Apply `migrations/rls_postgresql.sql`.
6. Test the database through `/settings/api-integrations`.

Free tier: available. Production volume or compute may require paid usage.

### Twilio SMS

Provider: https://console.twilio.com/

1. Create a Twilio account.
2. Create/verify an Indian sender or use an approved messaging service.
3. Copy Account SID and Auth Token.
4. Set `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, and `TWILIO_FROM_NUMBER`.
5. Set `SMS_PROVIDER=twilio` and `SMS_DEV_MODE=false`.
6. Test account authentication in the dashboard.

Cost: paid pay-as-you-go. A free trial may be available but is not suitable for
production delivery.

### SMTP Email

Provider recommendation: Google Workspace/Gmail App Passwords.

Provider: https://myaccount.google.com/apppasswords

1. Enable the provider's SMTP/account security.
2. Create an App Password or provider-specific SMTP credential.
3. Set `MAIL_SERVER`, `MAIL_PORT`, `MAIL_USERNAME`, `MAIL_PASSWORD`,
   `MAIL_USE_TLS`, and `MAIL_DEFAULT_SENDER`.
4. Test authentication in the dashboard.

Cost: free provider-dependent. Google Workspace has paid plans.

### Meta WhatsApp Cloud API

Provider: https://developers.facebook.com/apps/

1. Create a Meta Developer app.
2. Add WhatsApp.
3. Create or connect a WhatsApp Business phone number.
4. Copy the Phone Number ID and temporary/permanent access token.
5. Set `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_ACCESS_TOKEN`, and
   `WHATSAPP_API_ENABLED=true`.
6. Test the phone ID authentication in the dashboard.

Cost: Meta's free conversation allowance is limited; additional conversations
may incur Meta pricing.

### Razorpay Payment Gateway

Provider: https://dashboard.razorpay.com/

Not activated. Razorpay integration requires explicit approval because it may
charge transaction fees.

When approved:

1. Create a Razorpay account and complete KYC.
2. Create API keys in the dashboard.
3. Set `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET`.
4. Implement server-side order creation, signature verification, webhook
   verification, and reconciliation.

### Sentry Error Monitoring

Provider: https://sentry.io/

1. Create a project.
2. Copy the DSN.
3. Set `SENTRY_DSN`.
4. Add the server SDK and test a safe error event.

Free tier: available. Higher volume requires a paid plan.

### Supabase Storage

Provider: https://supabase.com/dashboard

Use only if local filesystem storage is no longer sufficient.

1. Create a private storage bucket.
2. Set `SUPABASE_URL`.
3. Set a server-only `SUPABASE_SERVICE_ROLE_KEY`.
4. Implement signed upload/download and retention.

The service-role key must never be exposed in browser code.

## 7. Missing / Manual Items

- Real Supabase PostgreSQL URL and credentials.
- Twilio account SID, auth token, and sender number.
- SMTP server credentials.
- WhatsApp phone number ID and access token.
- Razorpay approval, account KYC, API keys, webhook secret, and reconciliation.
- Sentry DSN.
- Supabase Storage URL/service-role key, if cloud file storage is required.
- Production domain/TLS and secret-manager configuration.
- Real staging/production connectivity tests.
- Real mobile camera barcode scanning test.
- Real Windows/Android/iPhone PWA install test.

## 8. Business Accuracy Notes

- UPI QR generation is local and does not verify payment.
- A payment gateway is required for payment status verification and reconciliation.
- `wa.me` sharing is available without API credentials.
- WhatsApp Cloud API success is not claimed until a real authenticated request
  succeeds.
- Email verification is server-side, but delivery is not claimed without SMTP.
- Database status is not connected when the current database is SQLite.
