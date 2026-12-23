from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

from flask import current_app
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image as RLImage, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


TEMPLATE_CHOICES = [
    ("simple", "Simple Professional Invoice"),
    ("professional_gst", "Classic Green Invoice"),
    ("modern_retail", "Premium Business Invoice"),
]

_FONT = "Helvetica"
_FONT_BOLD = "Helvetica-Bold"
_FONT_FILE = "/Library/Fonts/Arial Unicode.ttf"
if Path(_FONT_FILE).exists():
    try:
        pdfmetrics.registerFont(TTFont("SBUnicode", _FONT_FILE))
        pdfmetrics.registerFont(TTFont("SBUnicodeBold", _FONT_FILE))
        _FONT = "SBUnicode"
        _FONT_BOLD = "SBUnicodeBold"
    except Exception:
        pass


def _money(val) -> Decimal:
    try:
        return Decimal(str(val or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError):
        return Decimal("0.00")


def _fmt_money(val) -> str:
    return f"Rs. {_money(val):,.2f}"


def _fmt_qty(val) -> str:
    d = Decimal(str(val or 0)).normalize()
    s = format(d, "f")
    return s if "." not in s else s.rstrip("0").rstrip(".")


def _escape(text) -> str:
    return str(text or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _resolve_image(rel_path: str, max_w: float, max_h: float):
    if not rel_path:
        return None
    full = Path(current_app.config["UPLOAD_FOLDER"])
    full = full / rel_path
    if not full.exists() or not full.is_file():
        return None
    try:
        img = RLImage(str(full))
        if img.drawWidth <= 0 or img.drawHeight <= 0:
            return None
        scale = min(max_w / img.drawWidth, max_h / img.drawHeight, 1.0)
        img.drawWidth *= scale
        img.drawHeight *= scale
        return img
    except Exception:
        return None



def _amount_words(amount) -> str:
    ones = ["", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten",
            "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen", "Seventeen",
            "Eighteen", "Nineteen"]
    tens = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"]

    def below_hundred(n):
        return ones[n] if n < 20 else (tens[n // 10] + (" " + ones[n % 10] if n % 10 else ""))

    def below_thousand(n):
        if n >= 100:
            return below_hundred(n // 100) + " Hundred" + ((" " + below_hundred(n % 100)) if n % 100 else "")
        return below_hundred(n)

    value = int(_money(amount).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    decimal_part = _money(amount) - Decimal(value)
    paise = int(decimal_part * 100)
    if value == 0:
        words = "Zero"
    else:
        parts = []
        remaining = value
        for divisor, label in ((10000000, "Crore"), (100000, "Lakh"), (1000, "Thousand"), (1, "")):
            chunk = remaining // divisor
            if chunk:
                parts.append((below_thousand(chunk) if divisor == 1 else below_hundred(chunk)) + (" " + label if label else ""))
            remaining %= divisor
        words = " ".join(parts)
    paise_words = f" and {below_hundred(paise)} Paise" if paise else ""
    return f"Rupees {words}{paise_words} Only"


def _theme(template_name, settings):
    custom = getattr(settings, "brand_color", "#1E7A45") if settings else "#1E7A45"
    if template_name == "simple":
        primary = colors.HexColor("#26352D")
        light = colors.HexColor("#F2F6F3")
        border = colors.HexColor("#B8C5BC")
    elif template_name == "modern_retail":
        primary = colors.HexColor(custom or "#1E5F45")
        light = colors.HexColor("#EAF4EE")
        border = colors.HexColor("#A7C5B2")
    else:
        try:
            primary = colors.HexColor(custom or "#1E7A45")
        except Exception:
            primary = colors.HexColor("#1E7A45")
        light = colors.HexColor("#EDF6F0")
        border = colors.HexColor("#AED0BB")
    return primary, light, border


def generate_invoice_pdf(invoice, template_override: str | None = None) -> Path:
    shop = invoice.shop
    settings = shop.settings
    customer = invoice.customer
    template_name = template_override or invoice.template_name or (settings.default_template if settings else "professional_gst")
    if template_name not in dict(TEMPLATE_CHOICES):
        template_name = "professional_gst"

    out_dir = Path(current_app.config["GENERATED_INVOICES_FOLDER"]) / f"shop_{shop.id}"
    out_dir.mkdir(parents=True, exist_ok=True)
    safe_num = invoice.invoice_number.replace("/", "-").replace("\\", "-")
    pdf_path = out_dir / f"{safe_num}_{template_name}.pdf"

    primary, light_green, border = _theme(template_name, settings)
    base = getSampleStyleSheet()
    normal = ParagraphStyle("GreenNormal", parent=base["Normal"], fontName=_FONT, fontSize=7.6,
                            leading=9.8, textColor=colors.HexColor("#1F2933"))
    small = ParagraphStyle("GreenSmall", parent=normal, fontSize=6.6, leading=8.2)
    white = ParagraphStyle("GreenWhite", parent=normal, textColor=colors.white)
    heading = ParagraphStyle("GreenHeading", parent=normal, fontName=_FONT_BOLD, fontSize=25,
                             leading=28, textColor=primary)
    section = ParagraphStyle("GreenSection", parent=normal, fontName=_FONT_BOLD, fontSize=8,
                             leading=9.5, textColor=primary)
    right = ParagraphStyle("GreenRight", parent=small, alignment=TA_RIGHT)

    doc = SimpleDocTemplate(
        str(pdf_path), pagesize=A4,
        leftMargin=11 * mm, rightMargin=11 * mm,
        topMargin=9 * mm, bottomMargin=12 * mm,
        title=f"Invoice {invoice.invoice_number}", author=shop.name,
    )

    def page_chrome(canvas, doc_obj):
        canvas.saveState()
        canvas.setFillColor(light_green)
        canvas.rect(11 * mm, 5 * mm, A4[0] - 22 * mm, 4 * mm, fill=1, stroke=0)
        canvas.setFont(_FONT, 6.5)
        canvas.setFillColor(colors.HexColor("#55705F"))
        canvas.drawString(11 * mm, 3 * mm, f"{shop.name}  •  {invoice.invoice_number}")
        canvas.drawRightString(A4[0] - 11 * mm, 3 * mm, f"Page {doc_obj.page}")
        canvas.restoreState()

    logo = _resolve_image(shop.logo_path, 48 * mm, 28 * mm)
    stamp = _resolve_image(getattr(shop, "stamp_path", None), 28 * mm, 18 * mm)
    signature = _resolve_image(shop.signature_path, 34 * mm, 16 * mm)

    elements = []

    # Three-part reference-inspired header
    left_header = Paragraph(f"<font name='{_FONT_BOLD}' size='25' color='{primary.hexval()}'>"
                            f"{_escape(getattr(settings, 'invoice_heading', 'INVOICE') if settings else 'INVOICE')}</font>", heading)
    billed_lines = [f"<font name='{_FONT_BOLD}' color='{primary.hexval()}'>Billed By</font>",
                    f"<font name='{_FONT_BOLD}' size='9'>{_escape(shop.name)}</font>"]
    if shop.owner_name:
        billed_lines.append(f"Owner: {_escape(shop.owner_name)}")
    if shop.address:
        billed_lines.append(_escape(shop.address).replace("\n", "<br/>"))
    billed_lines.append(f"{_escape(shop.state)} ({_escape(shop.state_code)})")
    contact = []
    if shop.phone:
        contact.append(f"Mobile: {_escape(shop.phone)}")
    if shop.email:
        contact.append(f"Email: {_escape(shop.email)}")
    if contact:
        billed_lines.append("  |  ".join(contact))

    logo_cell = logo if logo else Paragraph("", normal)
    header = Table([[left_header, Paragraph("<br/>".join(billed_lines), normal), logo_cell]],
                   colWidths=[44 * mm, 86 * mm, 58 * mm])
    header.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BACKGROUND", (0, 0), (-1, -1), light_green),
        ("BOX", (0, 0), (-1, -1), 0.6, border),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("ALIGN", (2, 0), (2, 0), "RIGHT"),
    ]))
    elements.extend([header, Spacer(1, 5)])

    # Billed To, Invoice Details, Payment Record
    billed = [f"<font name='{_FONT_BOLD}' color='{primary.hexval()}'>Billed To</font>"]
    display_customer_name = invoice.display_customer_name
    if display_customer_name:
        billed.append(f"<font name='{_FONT_BOLD}' size='8.5'>{_escape(display_customer_name)}</font>")
    if customer.billing_address:
        billed.append(_escape(customer.billing_address).replace("\n", "<br/>"))
    if customer.gstin:
        billed.append(f"GSTIN: {_escape(customer.gstin)}")
    if getattr(customer, "pan", ""):
        billed.append(f"PAN: {_escape(customer.pan)}")
    if customer.phone:
        billed.append(f"Mobile: {_escape(customer.phone)}")

    invoice_lines = [f"<font name='{_FONT_BOLD}' color='{primary.hexval()}'>Invoice Details</font>",
                     f"Invoice No: <font name='{_FONT_BOLD}'>{_escape(invoice.invoice_number)}</font>",
                     f"Invoice Date: {_escape(invoice.invoice_date.strftime('%d-%m-%Y'))}"]
    if invoice.due_date:
        invoice_lines.append(f"Due Date: {_escape(invoice.due_date.strftime('%d-%m-%Y'))}")
    place = customer.state or shop.state
    place_code = customer.state_code or shop.state_code
    invoice_lines.append(f"Place of Supply: {_escape(place)} ({_escape(place_code)})")

    payment = [f"<font name='{_FONT_BOLD}' color='{primary.hexval()}'>Payment Record</font>",
               f"Paid: <font name='{_FONT_BOLD}'>{_fmt_money(invoice.paid_amount)}</font>",
               f"Due: <font name='{_FONT_BOLD}'>{_fmt_money(invoice.balance_due)}</font>",
               f"Status: {_escape(invoice.display_status.replace('_', ' ').title())}"]

    details = Table([[Paragraph("<br/>".join(billed), normal),
                      Paragraph("<br/>".join(invoice_lines), normal),
                      Paragraph("<br/>".join(payment), normal)]],
                    colWidths=[70 * mm, 58 * mm, 60 * mm])
    details.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BACKGROUND", (0, 0), (-1, -1), colors.white),
        ("BOX", (0, 0), (-1, -1), 0.5, border),
        ("LINEBEFORE", (1, 0), (-1, -1), 2, primary),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    elements.extend([details, Spacer(1, 6)])

    # Product table
    headers = ["Item", "Item Description", "HSN/SAC", "Qty", "GST%", "Taxable Amount", "SGST", "CGST", "Total Amount"]
    widths = [9 * mm, 54 * mm, 17 * mm, 12 * mm, 12 * mm, 23 * mm, 18 * mm, 18 * mm, 25 * mm]
    rows = [headers]
    for index, item in enumerate(invoice.items, start=1):
        desc = f"<font name='{_FONT_BOLD}'>{_escape(item.product_name_snapshot)}</font>"
        if item.sku_snapshot:
            desc += f"<br/><font size='6' color='#6B7B70'>SKU: {_escape(item.sku_snapshot)}</font>"
        hsn = getattr(item, "hsn_sac_snapshot", "") or "-"
        rows.append([
            str(index), Paragraph(desc, small), _escape(hsn), _fmt_qty(item.quantity),
            f"{_fmt_qty(item.gst_rate)}%", _fmt_money(item.taxable_value),
            _fmt_money(item.sgst_amount), _fmt_money(item.cgst_amount), _fmt_money(item.line_total),
        ])

    product_table = Table(rows, colWidths=widths, repeatRows=1, hAlign="LEFT")
    product_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), primary),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), _FONT_BOLD),
        ("FONTSIZE", (0, 0), (-1, 0), 7),
        ("FONTNAME", (0, 1), (-1, -1), _FONT),
        ("FONTSIZE", (0, 1), (-1, -1), 7),
        ("ALIGN", (0, 0), (0, -1), "CENTER"),
        ("ALIGN", (3, 0), (-1, -1), "RIGHT"),
        ("ALIGN", (1, 1), (2, -1), "LEFT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.35, border),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, light_green]),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
    ]))
    elements.extend([product_table, Spacer(1, 6)])

    # Payments history
    payments = sorted(invoice.payments, key=lambda p: (p.paid_at, p.id))
    payment_rows = [["Payment Date", "Payment Mode", "Status", "Amount", "Transaction Reference"]]
    for payment_record in payments:
        payment_rows.append([
            payment_record.paid_at.strftime("%d-%m-%Y"),
            payment_record.payment_method.replace("_", " ").title(),
            "Received",
            _fmt_money(payment_record.amount),
            _escape(payment_record.reference_number) or "-",
        ])
    if not payments:
        payment_rows.append(["-", "-", invoice.display_status.replace("_", " ").title(), _fmt_money(invoice.paid_amount), "-"])

    payments_table = Table(payment_rows, colWidths=[28 * mm, 32 * mm, 28 * mm, 28 * mm, 72 * mm], repeatRows=1)
    payments_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), light_green),
        ("TEXTCOLOR", (0, 0), (-1, 0), primary),
        ("FONTNAME", (0, 0), (-1, 0), _FONT_BOLD),
        ("FONTNAME", (0, 1), (-1, -1), _FONT),
        ("FONTSIZE", (0, 0), (-1, -1), 6.7),
        ("GRID", (0, 0), (-1, -1), 0.35, border),
        ("ALIGN", (3, 1), (3, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]))

    summary_left = Table([[Paragraph(f"<font name='{_FONT_BOLD}'>Invoice Total in Words</font><br/>"
                                     f"{_escape(_amount_words(invoice.grand_total))}", normal)]],
                         colWidths=[105 * mm])
    summary_left.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), light_green),
        ("BOX", (0, 0), (-1, -1), 0.4, border),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))

    discount = _money(invoice.item_discount_total) + _money(invoice.bill_discount_amount)
    totals = [
        ["Subtotal", _fmt_money(invoice.subtotal)],
        ["Discount", f"- {_fmt_money(discount)}"],
        ["Taxable Amount", _fmt_money(invoice.taxable_amount)],
    ]
    if invoice.supply_type == "inter_state":
        totals.append(["IGST", _fmt_money(invoice.igst_amount)])
    else:
        totals.append(["CGST", _fmt_money(invoice.cgst_amount)])
        totals.append(["SGST", _fmt_money(invoice.sgst_amount)])
    totals.extend([
        ["Round Off", _fmt_money(invoice.round_off)],
        ["Grand Total", _fmt_money(invoice.grand_total)],
    ])
    if getattr(invoice, "coupon_code", ""):
        totals.append([f"Coupon ({invoice.coupon_code})", f"- {_fmt_money(invoice.coupon_discount)}"])
    totals.extend([
        ["Paid Amount", _fmt_money(invoice.paid_amount)],
        ["TOTAL DUE", _fmt_money(invoice.balance_due)],
        ["Previous Outstanding", _fmt_money(invoice.previous_outstanding)],
        ["Current Invoice Outstanding", _fmt_money(invoice.current_invoice_outstanding)],
        ["TOTAL CUSTOMER OUTSTANDING", _fmt_money(invoice.total_customer_outstanding)],
    ])

    totals_table = Table(totals, colWidths=[43 * mm, 40 * mm])
    totals_table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), _FONT),
        ("FONTSIZE", (0, 0), (-1, -1), 7.2),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("GRID", (0, 0), (-1, -1), 0.3, border),
        ("ROWBACKGROUNDS", (0, 0), (-1, -2), [colors.white, light_green]),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("BACKGROUND", (0, -1), (-1, -1), light_green),
        ("FONTNAME", (0, -1), (-1, -1), _FONT_BOLD),
        ("FONTSIZE", (0, -1), (-1, -1), 10),
        ("TEXTCOLOR", (0, -1), (-1, -1), primary),
    ]))

    supply_meta = Table([
        [Paragraph(f"<font name='{_FONT_BOLD}'>Country of Supply:</font> India", small)],
        [Paragraph(f"<font name='{_FONT_BOLD}'>Place of Supply:</font> {_escape(place)} ({_escape(place_code)})", small)],
        [summary_left],
    ], colWidths=[105 * mm])
    supply_meta.setStyle(TableStyle([
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]))

    bottom = Table([[supply_meta, totals_table]], colWidths=[105 * mm, 83 * mm])
    bottom.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    elements.extend([payments_table, Spacer(1, 5), bottom, Spacer(1, 6)])

    # Light green footer
    terms = []
    terms.append(f"<font name='{_FONT_BOLD}' color='{primary.hexval()}'>Terms & Conditions</font>")
    if settings and getattr(settings, "payment_terms", ""):
        terms.append(f"Payment Terms: {_escape(settings.payment_terms).replace(chr(10), '<br/>')}")
    if settings and getattr(settings, "return_policy", ""):
        terms.append(f"Return Policy: {_escape(settings.return_policy).replace(chr(10), '<br/>')}")
    if settings and settings.terms_conditions:
        terms.append(_escape(settings.terms_conditions).replace("\n", "<br/>"))
    if invoice.invoice_notes:
        terms.append(f"Notes: {_escape(invoice.invoice_notes).replace(chr(10), '<br/>')}")
    if shop.email:
        terms.append(f"Support: {_escape(shop.email)}")
    if shop.phone:
        terms.append(f"Phone: {_escape(shop.phone)}")

    bank_lines = []
    if settings and getattr(settings, "show_bank_details", True):
        bank_lines.append(f"<font name='{_FONT_BOLD}' color='{primary.hexval()}'>Bank & Payment Details</font>")
        if getattr(settings, "account_holder_name", ""):
            bank_lines.append(f"Account Holder: {_escape(settings.account_holder_name)}")
        if settings.bank_name:
            bank_lines.append(f"Bank Name: {_escape(settings.bank_name)}")
        if settings.account_number:
            bank_lines.append(f"Account No: {_escape(settings.account_number)}")
        if settings.ifsc_code:
            bank_lines.append(f"IFSC: {_escape(settings.ifsc_code)}")
        if getattr(settings, "account_type", ""):
            bank_lines.append(f"Account Type: {_escape(settings.account_type)}")
        if settings.upi_id:
            bank_lines.append(f"UPI ID: {_escape(settings.upi_id)}")

    signature_block = []
    if signature:
        signature.hAlign = "RIGHT"
        signature_block.extend([signature, Spacer(1, 1)])
    if stamp:
        stamp.hAlign = "RIGHT"
        signature_block.extend([stamp, Spacer(1, 1)])
    signature_block.append(Paragraph(f"For {_escape(shop.name)}<br/><b>Authorized Signatory</b>", right))

    bank_cell = Paragraph("<br/>".join(bank_lines) if bank_lines else "", small)

    footer = Table([[Paragraph("<br/>".join(terms), small), bank_cell, signature_block]],
                   colWidths=[68 * mm, 80 * mm, 40 * mm])
    footer.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), light_green),
        ("BOX", (0, 0), (-1, -1), 0.5, border),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    elements.append(footer)

    doc.build(elements, onFirstPage=page_chrome, onLaterPages=page_chrome)
    return pdf_path
