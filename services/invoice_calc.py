from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_UP
from typing import Any
from extensions import db
from models.billing import Invoice
from models.shop import ShopSettings

TWO_PLACES = Decimal("0.01")
THREE_PLACES = Decimal("0.001")
HUNDRED = Decimal("100")


def to_decimal(val: Any, default: str = "0") -> Decimal:
    if val is None or val == "":
        return Decimal(default)
    if isinstance(val, Decimal):
        return val
    try:
        return Decimal(str(val).strip())
    except (InvalidOperation, ValueError):
        return Decimal(default)


def money(val: Decimal) -> Decimal:
    return val.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


@dataclass
class CalculatedItem:
    product_id: int | None
    product_name: str
    sku: str
    hsn_sac: str
    unit: str
    quantity: Decimal
    unit_price: Decimal
    discount_type: str
    discount_value: Decimal
    discount_amount: Decimal
    taxable_value: Decimal
    gst_rate: Decimal
    cgst_amount: Decimal
    sgst_amount: Decimal
    igst_amount: Decimal
    line_total: Decimal


@dataclass
class InvoiceCalculation:
    items: list[CalculatedItem]
    supply_type: str
    bill_discount_type: str
    bill_discount_value: Decimal
    subtotal: Decimal
    item_discount_total: Decimal
    bill_discount_amount: Decimal
    taxable_amount: Decimal
    cgst_amount: Decimal
    sgst_amount: Decimal
    igst_amount: Decimal
    tax_total: Decimal
    round_off: Decimal
    grand_total: Decimal


def calculate_invoice_totals(
    raw_items: list[dict],
    supply_type: str = "intra_state",
    bill_discount_type: str = "flat",
    bill_discount_value: Any = 0,
    rounding_mode: str = "nearest",
) -> InvoiceCalculation:
    """Server-side authoritative Decimal calculation for GST, discounts, and rounding."""
    if not raw_items:
        raise ValueError("At least one product item is required.")

    if supply_type not in ("intra_state", "inter_state"):
        supply_type = "intra_state"
    if bill_discount_type not in ("flat", "percent"):
        bill_discount_type = "flat"

    # First pass: compute line gross, item-level discount, and net pre-bill-discount value
    pre_bill_lines = []
    subtotal = Decimal("0.00")
    item_discount_total = Decimal("0.00")
    net_after_item_disc_sum = Decimal("0.00")

    for row in raw_items:
        qty = to_decimal(row.get("quantity"), "0").quantize(THREE_PLACES, rounding=ROUND_HALF_UP)
        unit_price = money(to_decimal(row.get("unit_price"), "0"))
        gst_rate = money(to_decimal(row.get("gst_rate"), "0"))
        d_type = row.get("discount_type", "flat")
        if d_type not in ("flat", "percent"):
            d_type = "flat"
        d_val = money(to_decimal(row.get("discount_value"), "0"))

        if qty <= Decimal("0"):
            raise ValueError(f"Quantity must be greater than zero for {row.get('product_name', 'item')}.")
        if unit_price < Decimal("0"):
            raise ValueError("Unit price cannot be negative.")
        if gst_rate < Decimal("0") or gst_rate > Decimal("100"):
            raise ValueError("GST rate must be between 0 and 100.")
        if d_val < Decimal("0"):
            raise ValueError("Item discount cannot be negative.")

        gross = money(qty * unit_price)
        if d_type == "percent":
            if d_val > HUNDRED:
                d_val = HUNDRED
            item_disc = money(gross * d_val / HUNDRED)
        else:
            item_disc = min(d_val, gross)

        net_line = money(gross - item_disc)
        subtotal += gross
        item_discount_total += item_disc
        net_after_item_disc_sum += net_line

        pre_bill_lines.append(
            {
                "product_id": row.get("product_id"),
                "product_name": str(row.get("product_name") or "").strip()[:160],
                "sku": str(row.get("sku") or "").strip()[:64],
                "hsn_sac": str(row.get("hsn_sac") or "").strip()[:32],
                "unit": str(row.get("unit") or "PCS").strip()[:24],
                "qty": qty,
                "unit_price": unit_price,
                "discount_type": d_type,
                "discount_value": d_val,
                "item_disc": item_disc,
                "net_line": net_line,
                "gst_rate": gst_rate,
            }
        )

    b_disc_val = money(to_decimal(bill_discount_value, "0"))
    if b_disc_val < Decimal("0"):
        raise ValueError("Bill discount cannot be negative.")

    if bill_discount_type == "percent":
        if b_disc_val > HUNDRED:
            b_disc_val = HUNDRED
        bill_discount_amount = money(net_after_item_disc_sum * b_disc_val / HUNDRED)
    else:
        bill_discount_amount = min(b_disc_val, net_after_item_disc_sum)

    # Second pass: proportionally allocate bill-level discount across items before GST calculation
    calc_items: list[CalculatedItem] = []
    allocated_bill_disc = Decimal("0.00")
    total_taxable = Decimal("0.00")
    total_cgst = Decimal("0.00")
    total_sgst = Decimal("0.00")
    total_igst = Decimal("0.00")

    for idx, line in enumerate(pre_bill_lines):
        if net_after_item_disc_sum > Decimal("0") and bill_discount_amount > Decimal("0"):
            if idx == len(pre_bill_lines) - 1:
                share = bill_discount_amount - allocated_bill_disc
            else:
                share = money(bill_discount_amount * line["net_line"] / net_after_item_disc_sum)
                allocated_bill_disc += share
        else:
            share = Decimal("0.00")

        taxable = max(Decimal("0.00"), money(line["net_line"] - share))
        gst_rate = line["gst_rate"]

        if supply_type == "inter_state":
            igst = money(taxable * gst_rate / HUNDRED)
            cgst = Decimal("0.00")
            sgst = Decimal("0.00")
        else:
            half_rate = gst_rate / Decimal("2")
            cgst = money(taxable * half_rate / HUNDRED)
            sgst = money(taxable * half_rate / HUNDRED)
            igst = Decimal("0.00")

        line_total = money(taxable + cgst + sgst + igst)

        total_taxable += taxable
        total_cgst += cgst
        total_sgst += sgst
        total_igst += igst

        calc_items.append(
            CalculatedItem(
                product_id=line["product_id"],
                product_name=line["product_name"],
                sku=line["sku"],
                hsn_sac=line["hsn_sac"],
                unit=line["unit"],
                quantity=line["qty"],
                unit_price=line["unit_price"],
                discount_type=line["discount_type"],
                discount_value=line["discount_value"],
                discount_amount=line["item_disc"],
                taxable_value=taxable,
                gst_rate=gst_rate,
                cgst_amount=cgst,
                sgst_amount=sgst,
                igst_amount=igst,
                line_total=line_total,
            )
        )

    tax_total = money(total_cgst + total_sgst + total_igst)
    unrounded_total = money(total_taxable + tax_total)

    if rounding_mode == "nearest":
        rounded = unrounded_total.quantize(Decimal("1"), rounding=ROUND_HALF_UP).quantize(TWO_PLACES)
    elif rounding_mode == "up":
        rounded = unrounded_total.quantize(Decimal("1"), rounding=ROUND_CEILING).quantize(TWO_PLACES)
    elif rounding_mode == "down":
        rounded = unrounded_total.quantize(Decimal("1"), rounding=ROUND_FLOOR).quantize(TWO_PLACES)
    else:
        rounded = unrounded_total

    round_off = money(rounded - unrounded_total)

    return InvoiceCalculation(
        items=calc_items,
        supply_type=supply_type,
        bill_discount_type=bill_discount_type,
        bill_discount_value=b_disc_val,
        subtotal=money(subtotal),
        item_discount_total=money(item_discount_total),
        bill_discount_amount=money(bill_discount_amount),
        taxable_amount=money(total_taxable),
        cgst_amount=money(total_cgst),
        sgst_amount=money(total_sgst),
        igst_amount=money(total_igst),
        tax_total=tax_total,
        round_off=round_off,
        grand_total=rounded,
    )


def allocate_invoice_number(shop_id: int) -> str:
    """Atomically allocate a guaranteed-unique invoice number for the given shop."""
    settings = (
        db.session.query(ShopSettings)
        .filter_by(shop_id=shop_id)
        .with_for_update()
        .first()
    )
    if not settings:
        settings = ShopSettings(shop_id=shop_id)
        db.session.add(settings)
        db.session.flush()

    prefix = (settings.invoice_prefix or "INV").strip().upper()
    seq = int(settings.next_invoice_seq or 1)

    while True:
        candidate = f"{prefix}-{seq:05d}"
        exists = (
            db.session.query(Invoice.id)
            .filter_by(shop_id=shop_id, invoice_number=candidate)
            .first()
        )
        seq += 1
        if not exists:
            settings.next_invoice_seq = seq
            return candidate


def allocate_credit_note_number(shop_id: int) -> str:
    """Allocate a unique credit note number when cancelling a finalized invoice."""
    settings = (
        db.session.query(ShopSettings)
        .filter_by(shop_id=shop_id)
        .with_for_update()
        .first()
    )
    if not settings:
        settings = ShopSettings(shop_id=shop_id)
        db.session.add(settings)
        db.session.flush()

    seq = int(settings.next_credit_note_seq or 1)
    while True:
        candidate = f"CN-{seq:05d}"
        exists = (
            db.session.query(Invoice.id)
            .filter_by(shop_id=shop_id, credit_note_number=candidate)
            .first()
        )
        seq += 1
        if not exists:
            settings.next_credit_note_seq = seq
            return candidate
