"""
PDF generation for Expense Invoices and Payment Receipts.

Invoice layout mirrors the reference image:
  - Company header (logo + name + address + GSTIN)
  - "EXPENSE INVOICE" title bar
  - Invoice meta grid (Invoice No, Date, Supplier, Site, Bill-to)
  - Line-items table (Sr.No | Description | Unit | Qty | Rate | Amount)
  - Total row + amount in words
  - Footer: Bank Details / Terms & Conditions | Seal | Authorised Signatory
"""

from decimal import Decimal
from html import escape
from io import BytesIO
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from sqlalchemy.orm import Session

from app.core.brand import BRAND
from app.models import Expense, Payment
from app.services.financial import get_total_paid

BACKEND_DIR = Path(__file__).resolve().parents[2]
PAGE_W, PAGE_H = A4
MARGIN = 15 * mm
CONTENT_W = PAGE_W - 2 * MARGIN

# Colours matching the reference image
HEADER_BLUE = colors.HexColor("#c5dced")
ROW_LIGHT = colors.HexColor("#eaf2f8")
BLACK = colors.black
WHITE = colors.white


# ── Helpers ───────────────────────────────────────────────────────────────────

def _money(value) -> str:
    v = Decimal(str(value or 0)).quantize(Decimal("0.01"))
    return f"\u20b9{v:,.2f}"


def _text(value) -> str:
    return escape(str(value)) if value not in (None, "") else "-"


def _num_to_words(n: Decimal) -> str:
    """Convert a Decimal rupee amount to words (simplified)."""
    ones = ["", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine",
            "Ten", "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen",
            "Seventeen", "Eighteen", "Nineteen"]
    tens = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"]

    def _below_1000(num: int) -> str:
        if num == 0:
            return ""
        elif num < 20:
            return ones[num]
        elif num < 100:
            return tens[num // 10] + (" " + ones[num % 10] if num % 10 else "")
        else:
            rest = _below_1000(num % 100)
            return ones[num // 100] + " Hundred" + (" " + rest if rest else "")

    rupees = int(n)
    if rupees == 0:
        return "Zero Rupees Only"

    parts = []
    crore = rupees // 10_000_000
    rupees %= 10_000_000
    lakh = rupees // 100_000
    rupees %= 100_000
    thousand = rupees // 1000
    rupees %= 1000

    if crore:
        parts.append(_below_1000(crore) + " Crore")
    if lakh:
        parts.append(_below_1000(lakh) + " Lakh")
    if thousand:
        parts.append(_below_1000(thousand) + " Thousand")
    if rupees:
        parts.append(_below_1000(rupees))

    return "Rupees " + " ".join(parts) + " Only"


def _logo_or_none(height_pt: float):
    logo_path = (BACKEND_DIR / BRAND["logo_path"]).resolve()
    if logo_path.is_file():
        return Image(str(logo_path), width=height_pt * 0.75, height=height_pt, kind="proportional")
    return None


def _document(title: str, story: list) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        rightMargin=MARGIN, leftMargin=MARGIN,
        topMargin=MARGIN, bottomMargin=MARGIN,
        title=title,
    )
    doc.build(story)
    return buf.getvalue()


def _styles():
    base = getSampleStyleSheet()
    normal = base["Normal"]
    bold_center = ParagraphStyle(
        "BoldCenter", parent=normal,
        fontName="Helvetica-Bold", alignment=1,
    )
    small = ParagraphStyle("Small", parent=normal, fontSize=8)
    small_bold = ParagraphStyle("SmallBold", parent=normal, fontSize=8, fontName="Helvetica-Bold")
    center = ParagraphStyle("Center", parent=normal, alignment=1)
    return base, bold_center, small, small_bold, center


# ── Company header (matches reference: logo left, name/address/GSTIN right) ───

def _company_header(styles_tuple) -> Table:
    base, bold_center, small, small_bold, center = styles_tuple
    logo = _logo_or_none(52)

    name_para = Paragraph(
        f"<b>{_text(BRAND['name']).upper()}</b>",
        ParagraphStyle("CompanyName", parent=base["Normal"],
                       fontName="Helvetica-Bold", fontSize=14, alignment=1),
    )
    addr_para = Paragraph(
        _text(BRAND["address"]),
        ParagraphStyle("Addr", parent=base["Normal"], fontSize=9, alignment=1),
    )
    gstin_para = Paragraph(
        f"<b>GSTIN: {_text(BRAND['gstin'])}</b>",
        ParagraphStyle("Gstin", parent=base["Normal"], fontSize=9, alignment=1),
    )

    if logo:
        header_data = [[logo, [name_para, Spacer(1, 3), addr_para, Spacer(1, 3), gstin_para]]]
        col_widths = [60, CONTENT_W - 60]
    else:
        header_data = [[[name_para, Spacer(1, 3), addr_para, Spacer(1, 3), gstin_para]]]
        col_widths = [CONTENT_W]

    t = Table(header_data, colWidths=col_widths)
    t.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 1, BLACK),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (0, 0), (0, 0), "CENTER"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    return t


# ── Expense Invoice ───────────────────────────────────────────────────────────

def generate_expense_invoice(db: Session, expense_id: int) -> bytes:
    expense = db.get(Expense, expense_id)
    if expense is None:
        raise LookupError("Expense not found")

    st = _styles()
    base, bold_center, small, small_bold, center = st
    story: list = []

    # 1. Company header
    story.append(_company_header(st))
    story.append(Spacer(1, 4))

    # 2. Title bar
    title_table = Table(
        [[Paragraph("<b>EXPENSE INVOICE</b>",
                    ParagraphStyle("Title", parent=base["Normal"],
                                   fontName="Helvetica-Bold", fontSize=13, alignment=1))]],
        colWidths=[CONTENT_W],
    )
    title_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), HEADER_BLUE),
        ("BOX", (0, 0), (-1, -1), 1, BLACK),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(title_table)

    # 3. Invoice meta grid (2-column, 4 rows)
    inv_date = _text(expense.invoice_date or expense.created_at.date())
    half = CONTENT_W / 2

    def _cell(label: str, value: str) -> Paragraph:
        return Paragraph(f"<b>{label}:</b> {value}", small)

    meta_rows = [
        [_cell("Invoice No", expense.expense_number),
         _cell("Site", f"{_text(expense.site.name)} ({_text(expense.site.site_code)})")],
        [_cell("Invoice Date", inv_date),
         _cell("Supplier", _text(expense.supplier.name))],
        [_cell("Supplier GSTIN", _text(expense.supplier.gstin)),
         _cell("Category", _text(expense.category.name))],
        [_cell("Bill To", _text(expense.recipient_name or BRAND["name"])),
         _cell("Address", _text(expense.recipient_address or expense.site.address))],
    ]
    meta_table = Table(meta_rows, colWidths=[half, half])
    meta_table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, BLACK),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(meta_table)

    # 4. Line-items table
    # Columns: Sr.No | Description | Unit | Qty | Rate | Amount
    col_w = [28, CONTENT_W - 28 - 40 - 40 - 60 - 60, 40, 40, 60, 60]
    header_row = [
        Paragraph("<b>Sr.No</b>", small_bold),
        Paragraph("<b>Production / Description</b>", small_bold),
        Paragraph("<b>Unit</b>", small_bold),
        Paragraph("<b>Qty</b>", small_bold),
        Paragraph("<b>Rate</b>", small_bold),
        Paragraph("<b>Amount</b>", small_bold),
    ]
    rows = [header_row]
    for idx, item in enumerate(expense.items, 1):
        rows.append([
            str(idx),
            Paragraph(_text(item.item_name), small),
            _text(item.unit),
            str(item.quantity),
            _money(item.unit_price),
            _money(item.line_total),
        ])

    if Decimal(str(expense.additional_charges or 0)) > 0:
        rows.append(["", Paragraph("Additional Charges", small), "", "", "", _money(expense.additional_charges)])

    # Totals row
    rows.append([
        "", Paragraph("<b>TOTAL</b>", small_bold), "",
        "", "", Paragraph(f"<b>{_money(expense.total_amount)}</b>", small_bold),
    ])

    items_table = Table(rows, colWidths=col_w, repeatRows=1)
    items_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), HEADER_BLUE),
        ("GRID", (0, 0), (-1, -1), 0.5, BLACK),
        ("ALIGN", (0, 0), (0, -1), "CENTER"),
        ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BACKGROUND", (0, -1), (-1, -1), ROW_LIGHT),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(items_table)

    # 5. Amount in words
    words_table = Table(
        [[Paragraph(
            f"<b>Total Invoice Amount (In words):</b>   {_num_to_words(expense.total_amount)}",
            small,
        )]],
        colWidths=[CONTENT_W],
    )
    words_table.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.5, BLACK),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(words_table)

    # 6. Notes
    if expense.notes:
        story.append(Spacer(1, 4))
        story.append(Paragraph(f"<b>Notes:</b> {_text(expense.notes)}", small))

    # 7. Footer: Bank Details | Seal | Authorised Signatory
    footer_rows = [
        [
            Paragraph("<b>Bank Details</b>", small_bold),
            "",
            Paragraph(
                "Certified that the particulars given above are true and correct",
                ParagraphStyle("FooterRight", parent=small, alignment=2),
            ),
        ],
        ["", "", Paragraph(f"<b>{BRAND['for_line']}</b>",
                           ParagraphStyle("ForLine", parent=small_bold, alignment=2))],
        [Paragraph("<b>Terms &amp; Conditions</b>", small_bold), "", ""],
        ["", "", ""],
        ["", Paragraph("<b>Common Seal</b>", ParagraphStyle("Seal", parent=small_bold, alignment=1)),
         Paragraph("<b>Authorised Signatory</b>", ParagraphStyle("Sig", parent=small_bold, alignment=2))],
    ]
    fw = CONTENT_W / 3
    footer_table = Table(footer_rows, colWidths=[fw, fw, fw], rowHeights=[18, 18, 18, 30, 18])
    footer_table.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.5, BLACK),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, BLACK),
        ("BACKGROUND", (0, 0), (0, -1), ROW_LIGHT),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("SPAN", (0, 0), (0, 1)),   # Bank Details spans 2 rows
        ("SPAN", (0, 2), (0, 4)),   # Terms spans 3 rows
        ("SPAN", (1, 0), (1, 3)),   # middle blank
    ]))
    story.append(Spacer(1, 6))
    story.append(footer_table)

    return _document(f"Expense Invoice {expense.expense_number}", story)


# ── Payment Receipt ───────────────────────────────────────────────────────────

def generate_payment_receipt(db: Session, expense_id: int, payment_id: int) -> bytes:
    expense = db.get(Expense, expense_id)
    payment = db.get(Payment, payment_id)
    if expense is None:
        raise LookupError("Expense not found")
    if payment is None or payment.expense_id != expense_id:
        raise LookupError("Payment not found")

    current_paid = get_total_paid(db, expense_id)
    previous_paid = current_paid - payment.amount
    outstanding = max(expense.total_amount - current_paid, Decimal("0.00"))

    st = _styles()
    base, bold_center, small, small_bold, center = st
    story: list = []

    story.append(_company_header(st))
    story.append(Spacer(1, 4))

    # Title bar
    title_table = Table(
        [[Paragraph("<b>PAYMENT RECEIPT</b>",
                    ParagraphStyle("RTitle", parent=base["Normal"],
                                   fontName="Helvetica-Bold", fontSize=13, alignment=1))]],
        colWidths=[CONTENT_W],
    )
    title_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), HEADER_BLUE),
        ("BOX", (0, 0), (-1, -1), 1, BLACK),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(title_table)

    # Receipt details table
    half = CONTENT_W / 2

    def _cell(label: str, value: str) -> Paragraph:
        return Paragraph(f"<b>{label}:</b> {value}", small)

    mode_val = getattr(payment.payment_mode, "value", str(payment.payment_mode))
    detail_rows = [
        [_cell("Receipt Number", f"RCP-{payment.id:06d}"),
         _cell("Receipt Date", _text(payment.payment_date))],
        [_cell("Expense No", _text(expense.expense_number)),
         _cell("Site", _text(expense.site.name))],
        [_cell("Supplier / Payee", _text(expense.supplier.name)),
         _cell("Payment Date", _text(payment.payment_date))],
        [_cell("Payment Amount", _money(payment.amount)),
         _cell("Payment Method", _text(mode_val))],
        [_cell("Reference Number", _text(payment.reference_number)),
         _cell("Previous Total Paid", _money(previous_paid))],
        [_cell("Current Total Paid", _money(current_paid)),
         _cell("Outstanding After Payment", _money(outstanding))],
    ]
    detail_table = Table(detail_rows, colWidths=[half, half])
    detail_table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, BLACK),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(detail_table)

    if payment.remarks:
        story.append(Spacer(1, 6))
        story.append(Paragraph(f"<b>Notes:</b> {_text(payment.remarks)}", small))

    # Footer
    story.append(Spacer(1, 10))
    footer_rows = [
        ["", Paragraph(
            "Certified that the particulars given above are true and correct",
            ParagraphStyle("FRight", parent=small, alignment=2),
        )],
        ["", Paragraph(f"<b>{BRAND['for_line']}</b>",
                       ParagraphStyle("ForLine2", parent=small_bold, alignment=2))],
        ["", ""],
        [Paragraph("<b>Common Seal</b>", ParagraphStyle("Seal2", parent=small_bold, alignment=1)),
         Paragraph("<b>Authorised Signatory</b>", ParagraphStyle("Sig2", parent=small_bold, alignment=2))],
    ]
    fw = CONTENT_W / 2
    footer_table = Table(footer_rows, colWidths=[fw, fw], rowHeights=[18, 18, 30, 18])
    footer_table.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.5, BLACK),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, BLACK),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(footer_table)

    return _document(f"Payment Receipt RCP-{payment.id:06d}", story)
