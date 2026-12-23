from io import BytesIO
from urllib.parse import quote

import qrcode


def build_upi_uri(
    upi_id: str,
    payee_name: str,
    amount: float | None = None,
    note: str = "",
) -> str:
    upi_id = (upi_id or "").strip()
    if "@" not in upi_id:
        raise ValueError("A valid UPI ID is required.")
    params = [
        ("pa", upi_id),
        ("pn", (payee_name or "SmartBill Shop").strip()),
        ("cu", "INR"),
    ]
    if amount is not None:
        if amount <= 0:
            raise ValueError("UPI amount must be greater than zero.")
        params.append(("am", f"{amount:.2f}"))
    if note:
        params.append(("tn", note.strip()))
    return "upi://pay?" + "&".join(
        f"{key}={quote(str(value), safe='')}" for key, value in params
    )


def generate_upi_qr_png(upi_uri: str) -> BytesIO:
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=4,
    )
    qr.add_data(upi_uri)
    qr.make(fit=True)
    image = qr.make_image(fill_color="#0f172a", back_color="white")
    output = BytesIO()
    image.save(output, format="PNG")
    output.seek(0)
    return output
