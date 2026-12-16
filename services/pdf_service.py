from decimal import Decimal
from pathlib import Path
from flask import current_app
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image as RLImage, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


TEMPLATE_CHOICES = [
    ("simple", "Simple Invoice"),
    ("professional_gst", "Professional GST Invoice"),
    ("modern_retail", "Modern Retail Invoice"),
]


def _fmt_money(val) -> str:
    return f"Rs. {Decimal(str(val or 0)):,.2f}"


def _fmt_qty(val) -> str:
    d = Decimal(str(val or 0)).normalize()
    s = format(d, "f")
    return s if "." not in s else s.rstrip("0").rstrip(".")


def _resolve_image(rel_path: str, max_w: float, max_h: float):
    if not rel_path:
        return None
    full = Path(current_app.config["UPLOAD_FOLDER"]) / rel_path
    if not full.exists() or not full.is_file():
        return None
    try:
        img = RLImage(str(full))
        iw, ih = img.drawWidth, img.drawHeight
        if iw <= 0 or ih <= 0:
            return None
        scale = min(max_w / iw, max_h / ih, 1.0)
        img.drawWidth = iw * scale
        img.drawHeight = ih * scale
        return img
    except Exception:
        return None


def _theme_palette(template_name: str):
    if template_name == "simple":
        return {
            "primary": colors.HexColor("#1e293b"),
            "accent": colors.HexColor("#475569"),
            "tint": colors.HexColor("#f8fafc"),
            "border": colors.HexColor("#cbd5e1"),
            "title": "INVOICE",
        }
    if template_name == "modern_retail":
        return {
            "primary": colors.HexColor("#4f46e5"),
            "accent": colors.HexColor("#0d9488"),
            "tint": colors.HexColor("#eef2ff"),
            "border": colors.HexColor("#c7d2fe"),
            "title": "RETAIL TAX INVOICE",
        }
    return {
        "primary": colors.HexColor("#0f172a"),
        "accent": colors.HexColor("#2563eb"),
        "tint": colors.HexColor("#eff6ff"),
        "border": colors.HexColor("#bfdbfe"),
        "title": "TAX INVOICE",
    }


def generate_invoice_pdf(invoice, template_override: str | None = None) -> Path:
    """Render an invoice into a downloadable PDF using one of the 3 SmartBill templates."""
    shop = invoice.shop
    settings = shop.settings
    customer = invoice.customer
    template_name = template_override or invoice.template_name or (
        settings.default_template if settings else "professional_gst"
    )
    if template_name not in dict(TEMPLATE_CHOICES):
        template_name = "professional_gst"

    out_dir = Path(current_app.config["GENERATED_INVOICES_FOLDER"]) / f"shop_{shop.id}"
    out_dir.mkdir(parents=True, exist_ok=True)
    safe_num = invoice.invoice_number.replace("/", "-").replace("\\", "-")
    pdf_path = out_dir / f"{safe_num}_{template_name}.pdf"

    palette = _theme_palette(template_name)
    styles = getSampleStyleSheet()
    normal = ParagraphStyle("SBNormal", parent=styles["Normal"], fontSize=8.5, leading=11.5, textColor=colors.HexColor("#1e293b"))
    muted = ParagraphStyle("SBMuted", parent=styles["Normal"], fontSize=8, leading=10.5, textColor=colors.HexColor("#64748b"))
    heading = ParagraphStyle("SBHeading", parent=styles["Normal"], fontSize=14, leading=17, fontName="Helvetica-Bold", textColor=palette["primary"])
    subhead = ParagraphStyle("SBSubhead", parent=styles["Normal"], fontSize=9.5, leading=12, fontName="Helvetica-Bold", textColor=palette["primary"])
    white_head = ParagraphStyle("SBWhiteHead", parent=styles["Normal"], fontSize=13, leading=16, fontName="Helvetica-Bold", textColor=colors.white)
    white_small = ParagraphStyle("SBWhiteSmall", parent=styles["Normal"], fontSize=8.5, leading=11, textColor=colors.HexColor("#e2e8f0"))

    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=12 * mm,
        bottomMargin=14 * mm,
        title=f"Invoice {invoice.invoice_number}",
    )

    elements = []
    logo = _resolve_image(shop.logo_path, 34 * mm, 20 * mm)

    # Header section varies cleanly by template
    shop_info_html = (
        f"<b>{shop.name}</b><br/>"
        f"{(shop.address or '').replace(chr(10), '<br/>')}<br/>"
        f"Phone: {shop.phone} | Email: {shop.email}<br/>"
        f"{f'GSTIN: {shop.gstin} | ' if shop.gstin else ''}State: {shop.state} ({shop.state_code})"
    )

    inv_meta_html = (
        f"<b>Invoice #:</b> {invoice.invoice_number}<br/>"
        f"<b>Date:</b> {invoice.invoice_date.strftime('%d-%b-%Y')}<br/>"
        f"<b>Status:</b> {invoice.display_status.replace('_', ' ').title()}<br/>"
        f"<b>Supply:</b> {'Inter-State (IGST)' if invoice.supply_type == 'inter_state' else 'Intra-State (CGST+SGST)'}"
    )
    if invoice.credit_note_number:
        inv_meta_html += f"<br/><b>Credit Note:</b> {invoice.credit_note_number}"

    if template_name == "modern_retail":
        left_cell = [logo, Spacer(1, 3)] if logo else []
        left_cell.append(Paragraph(f"<b>{shop.name}</b>", white_head))
        left_cell.append(Paragraph(f"{shop.phone} | {shop.email}", white_small))
        if shop.gstin:
            left_cell.append(Paragraph(f"GSTIN: {shop.gstin} | {shop.state} ({shop.state_code})", white_small))
        right_cell = [
            Paragraph(palette["title"], ParagraphStyle("RTitle", parent=white_head, alignment=2)),
            Spacer(1, 3),
            Paragraph(inv_meta_html.replace("<b>", "<font color='#ffffff'><b>").replace("</b>", "</b></font>"),
                      ParagraphStyle("RMeta", parent=white_small, alignment=2)),
        ]
        banner = Table([[left_cell, right_cell]], colWidths=[112 * mm, 70 * mm])
        banner.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), palette["primary"]),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 10),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
        ]))
        elements.append(banner)
    else:
        left_cell = [logo, Spacer(1, 4)] if logo else []
        left_cell.append(Paragraph(shop_info_html, normal))
        right_cell = [
            Paragraph(palette["title"], ParagraphStyle("TitleR", parent=heading, alignment=2)),
            Spacer(1, 4),
            Paragraph(inv_meta_html, ParagraphStyle("MetaR", parent=normal, alignment=2)),
        ]
        header_tbl = Table([[left_cell, right_cell]], colWidths=[114 * mm, 68 * mm])
        header_tbl.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LINEBELOW", (0, 0), (-1, 0), 1.5, palette["primary"]),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
        ]))
        elements.append(header_tbl)

    elements.append(Spacer(1, 8))

    # Customer + Billing Info
    cust_html = (
        f"<b>Bill To:</b><br/>"
        f"<b>{customer.name}</b><br/>"
        f"Mobile: {customer.phone}"
        f"{f' | Email: {customer.email}' if customer.email else ''}<br/>"
        f"{(customer.billing_address or 'N/A').replace(chr(10), '<br/>')}"
        f"{f'<br/>GSTIN: {customer.gstin}' if customer.gstin else ''}"
        f"{f' | State: {customer.state} ({customer.state_code})' if customer.state else ''}"
    )

    pay_summary_html = (
        f"<b>Payment Summary:</b><br/>"
        f"Grand Total: <b>{_fmt_money(invoice.grand_total)}</b><br/>"
        f"Paid Amount: {_fmt_money(invoice.paid_amount)}<br/>"
        f"Balance Due: <b>{_fmt_money(invoice.balance_due)}</b>"
    )
    if invoice.payment_notes:
        pay_summary_html += f"<br/>Notes: {invoice.payment_notes}"

    info_box = Table(
        [[Paragraph(cust_html, normal), Paragraph(pay_summary_html, normal)]],
        colWidths=[112 * mm, 70 * mm],
    )
    info_box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), palette["tint"]),
        ("BOX", (0, 0), (-1, -1), 0.6, palette["border"]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    elements.append(info_box)
    elements.append(Spacer(1, 8))

    # Line items table
    is_gst_detail = template_name != "simple"
    if is_gst_detail:
        headers = ["#", "Item / SKU", "Qty", "Rate", "Disc", "Taxable", "GST%", "Tax Amt", "Total"]
        col_widths = [8 * mm, 52 * mm, 16 * mm, 21 * mm, 17 * mm, 22 * mm, 13 * mm, 16 * mm, 17 * mm]
    else:
        headers = ["#", "Product Description", "Qty", "Unit Price", "Discount", "GST", "Total"]
        col_widths = [9 * mm, 69 * mm, 18 * mm, 23 * mm, 20 * mm, 20 * mm, 23 * mm]

    rows = [headers]
    for idx, item in enumerate(invoice.items, start=1):
        tax_amt = Decimal(str(item.cgst_amount or 0)) + Decimal(str(item.sgst_amount or 0)) + Decimal(str(item.igst_amount or 0))
        sku_note = f" ({item.sku_snapshot})" if item.sku_snapshot else ""
        desc_para = Paragraph(f"<b>{item.product_name_snapshot}</b>{sku_note}", normal)
        qty_str = f"{_fmt_qty(item.quantity)} {item.unit_snapshot}"
        if is_gst_detail:
            rows.append([
                str(idx),
                desc_para,
                qty_str,
                f"{Decimal(str(item.unit_price)):,.2f}",
                f"{Decimal(str(item.discount_amount)):,.2f}",
                f"{Decimal(str(item.taxable_value)):,.2f}",
                f"{Decimal(str(item.gst_rate)):g}%",
                f"{tax_amt:,.2f}",
                f"{Decimal(str(item.line_total)):,.2f}",
            ])
        else:
            rows.append([
                str(idx),
                desc_para,
                qty_str,
                f"{Decimal(str(item.unit_price)):,.2f}",
                f"{Decimal(str(item.discount_amount)):,.2f}",
                f"{tax_amt:,.2f}",
                f"{Decimal(str(item.line_total)):,.2f}",
            ])

    item_tbl = Table(rows, colWidths=col_widths, repeatRows=1)
    item_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), palette["primary"]),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("ALIGN", (0, 0), (0, -1), "CENTER"),
        ("ALIGN", (2, 0), (-1, -1), "RIGHT"),
        ("ALIGN", (1, 0), (1, -1), "LEFT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.4, palette["border"]),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]))
    elements.append(item_tbl)
    elements.append(Spacer(1, 8))

    # Left: Bank / UPI + Terms; Right: Totals Breakdown
    bank_lines = []
    if settings and (settings.bank_name or settings.account_number or settings.upi_id):
        bank_lines.append("<b>Bank & UPI Details</b>")
        if settings.bank_name:
            bank_lines.append(f"Bank: {settings.bank_name} {f'({settings.branch_name})' if settings.branch_name else ''}")
        if settings.account_number:
            bank_lines.append(f"A/C: {settings.account_number} | IFSC: {settings.ifsc_code}")
        if settings.upi_id:
            bank_lines.append(f"UPI ID: <b>{settings.upi_id}</b>")

    if invoice.invoice_notes:
        bank_lines.append(f"<br/><b>Invoice Notes:</b> {invoice.invoice_notes}")
    if settings and settings.terms_conditions:
        terms = settings.terms_conditions.replace("\n", "<br/>")
        bank_lines.append(f"<br/><b>Terms & Conditions:</b><br/>{terms}")

    left_bottom = Paragraph("<br/>".join(bank_lines) if bank_lines else "Thank you for your business!", muted)

    totals_rows = [
        ["Subtotal", _fmt_money(invoice.subtotal)],
        ["Item Discounts", f"- {_fmt_money(invoice.item_discount_total)}"],
        ["Bill Discount", f"- {_fmt_money(invoice.bill_discount_amount)}"],
        ["Taxable Value", _fmt_money(invoice.taxable_amount)],
    ]
    if invoice.supply_type == "inter_state":
        totals_rows.append(["IGST", _fmt_money(invoice.igst_amount)])
    else:
        totals_rows.append(["CGST", _fmt_money(invoice.cgst_amount)])
        totals_rows.append(["SGST", _fmt_money(invoice.sgst_amount)])
    if Decimal(str(invoice.round_off or 0)) != Decimal("0.00"):
        totals_rows.append(["Round Off", _fmt_money(invoice.round_off)])
    totals_rows.append(["Grand Total", _fmt_money(invoice.grand_total)])

    totals_tbl = Table(totals_rows, colWidths=[38 * mm, 34 * mm])
    totals_tbl.setStyle(TableStyle([
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("LINEABOVE", (0, -1), (-1, -1), 1.0, palette["primary"]),
        ("BACKGROUND", (0, -1), (-1, -1), palette["tint"]),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("TEXTCOLOR", (0, -1), (-1, -1), palette["primary"]),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("BOX", (0, 0), (-1, -1), 0.5, palette["border"]),
    ]))

    bottom_grid = Table([[left_bottom, totals_tbl]], colWidths=[106 * mm, 76 * mm])
    bottom_grid.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
    ]))
    elements.append(bottom_grid)
    elements.append(Spacer(1, 12))

    # Footer & Authorized Signature
    sig_img = _resolve_image(shop.signature_path, 35 * mm, 16 * mm)
    sig_block = [Paragraph(f"For <b>{shop.name}</b>", ParagraphStyle("SigT", parent=normal, alignment=2))]
    if sig_img:
        sig_img.hAlign = "RIGHT"
        sig_block.append(Spacer(1, 3))
        sig_block.append(sig_img)
    else:
        sig_block.append(Spacer(1, 16))
    sig_block.append(Paragraph("Authorized Signatory", ParagraphStyle("SigB", parent=muted, alignment=2)))

    footer_msg = settings.invoice_footer if settings else "Thank you for your business!"
    footer_tbl = Table(
        [[Paragraph(footer_msg, muted), sig_block]],
        colWidths=[112 * mm, 70 * mm],
    )
    footer_tbl.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "BOTTOM"),
        ("LINEABOVE", (0, 0), (-1, 0), 0.5, palette["border"]),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
    ]))
    elements.append(footer_tbl)

    doc.build(elements)
    return pdf_path
