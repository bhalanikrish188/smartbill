import hashlib
import hmac
import secrets
from flask import current_app
from requests import RequestException, post


def normalize_mobile(value: str) -> str:
    digits = "".join(char for char in (value or "") if char.isdigit())
    if digits.startswith("91") and len(digits) == 12:
        digits = digits[2:]
    return digits


def is_valid_indian_mobile(value: str) -> bool:
    mobile = normalize_mobile(value)
    return len(mobile) == 10 and mobile[0] in "6789"


def generate_otp() -> str:
    if current_app.config.get("SMS_DEV_MODE", False):
        test_otp = current_app.config.get("SMS_TEST_OTP", "")
        if test_otp:
            return str(test_otp)
    return f"{secrets.randbelow(1_000_000):06d}"


def hash_otp(otp: str) -> str:
    pepper = current_app.config.get("OTP_PEPPER", "")
    return hmac.new(pepper.encode("utf-8"), otp.encode("utf-8"), hashlib.sha256).hexdigest()


def verify_otp_hash(otp: str, expected_hash: str) -> bool:
    return hmac.compare_digest(hash_otp(otp), expected_hash)


def send_sms(mobile: str, message: str) -> None:
    provider = current_app.config.get("SMS_PROVIDER", "twilio").lower()
    if provider == "console":
        if not current_app.config.get("SMS_DEV_MODE", False):
            raise RuntimeError("Console SMS provider is disabled outside development/testing.")
        current_app.logger.info("DEV SMS to %s: %s", mobile, message)
        return

    if provider != "twilio":
        raise RuntimeError(f"Unsupported SMS provider: {provider}")

    account_sid = current_app.config.get("TWILIO_ACCOUNT_SID", "")
    auth_token = current_app.config.get("TWILIO_AUTH_TOKEN", "")
    from_number = current_app.config.get("TWILIO_FROM_NUMBER", "")
    if not account_sid or not auth_token or not from_number:
        raise RuntimeError("Twilio SMS credentials are not configured.")

    url = f"https://api.twilio.com/2010-04-01/Accounts/{account_sid}/Messages.json"
    try:
        response = post(
            url,
            auth=(account_sid, auth_token),
            data={"To": f"+91{mobile}", "From": from_number, "Body": message},
            timeout=15,
        )
        response.raise_for_status()
    except RequestException as exc:
        raise RuntimeError("SMS provider request failed.") from exc
