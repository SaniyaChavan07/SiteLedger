"""
PDF generation for Expense Invoices and Payment Receipts.
"""

from decimal import Decimal
from io import BytesIO
from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.fonts import addMapping
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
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

HEADER_BLUE = colors.HexColor("#c5dced")
ROW_LIGHT = colors.HexColor("#eaf2f8")
BLACK = colors.black
WHITE = colors.white
UNICODE_FONT = "NotoSansDevanagari"
UNICODE_FONT_BOLD = "NotoSansDevanagariBold"


def _register_unicode_fonts() -> None:
    font_dir = Path(__file__).resolve().parents[1] / "fonts"
    regular = font_dir / "NotoSansDevanagari-Regular.ttf"
    bold = font_dir / "NotoSansDevanagari-Bold.ttf"
    if regular.is_file():
        pdfmetrics.registerFont(TTFont(UNICODE_FONT, str(regular)))
    if bold.is_file():
        pdfmetrics.registerFont(TTFont(UNICODE_FONT_BOLD, str(bold)))
    if regular.is_file() and bold.is_file():
        pdfmetrics.registerFontFamily(
            UNICODE_FONT,
            normal=UNICODE_FONT,
            bold=UNICODE_FONT_BOLD,
            italic=UNICODE_FONT,
            boldItalic=UNICODE_FONT_BOLD,
        )
        addMapping(UNICODE_FONT, 0, 0, UNICODE_FONT)
        addMapping(UNICODE_FONT, 1, 0, UNICODE_FONT_BOLD)
        addMapping(UNICODE_FONT_BOLD, 0, 0, UNICODE_FONT_BOLD)
        addMapping(UNICODE_FONT_BOLD, 1, 0, UNICODE_FONT_BOLD)


_register_unicode_fonts()


# â”€â”€ Helpers â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

def _money(value) -> str:
    v = Decimal(str(value or 0)).quantize(Decimal("0.01"))
    return f"{v:,.2f}"


def _text(value) -> str:
    if value in (None, ""):
        return "-"
    s = str(value)
    # Remove any non-printable / control characters that render as black squares
    return "".join(ch for ch in s if ch.isprintable() or ch in ("\n", "\t"))


def _quantity(value) -> str:
    """Render quantities without an unnecessary fixed decimal suffix."""
    if value in (None, ""):
        return "-"
    quantity = Decimal(str(value))
    if quantity == quantity.to_integral():
        return f"{quantity:.0f}"
    return f"{quantity.normalize():f}"


def _timestamp(value=None) -> str:
    """Normalize timestamps to readable India Standard Time."""
    from datetime import datetime, timezone
    from zoneinfo import ZoneInfo

    timestamp = value or datetime.now(timezone.utc)
    if isinstance(timestamp, datetime):
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=timezone.utc)
        timestamp = timestamp.astimezone(ZoneInfo("Asia/Kolkata"))
        return timestamp.strftime("%d-%b-%Y %I:%M:%S %p IST")
    return _text(timestamp)


def _fmt_date(value) -> str:
    """Format a date/datetime/string as DD-Mon-YYYY."""
    if value is None:
        return "-"
    try:
        from datetime import date, datetime
        if isinstance(value, datetime):
            d = value.date()
        elif isinstance(value, date):
            d = value
        else:
            s = str(value)[:10]
            d = date.fromisoformat(s)
        return d.strftime("%d-%b-%Y")
    except Exception:
        return _text(value)


def _num_to_words(n: Decimal) -> str:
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
    normal.fontName = UNICODE_FONT
    bold_center = ParagraphStyle(
        "BoldCenter", parent=normal,
        fontName=UNICODE_FONT_BOLD, alignment=2,
    )
    small = ParagraphStyle("Small", parent=normal, fontSize=8, leading=11, fontName=UNICODE_FONT)
    small_bold = ParagraphStyle("SmallBold", parent=normal, fontSize=8, fontName=UNICODE_FONT_BOLD, leading=11)
    center = ParagraphStyle("Center", parent=normal, alignment=1)
    return base, bold_center, small, small_bold, center


def _company_header(styles_tuple) -> Table:
    base, bold_center, small, small_bold, center = styles_tuple
    logo = _logo_or_none(55)

    name_para = Paragraph(
        f"<b>{_text(BRAND['name']).upper()}</b>",
        ParagraphStyle("CompanyName", parent=base["Normal"],
                       fontName="Helvetica-Bold", fontSize=14, alignment=1),
    )
    address_para = Paragraph(
        _text(BRAND["address"]),
        ParagraphStyle("CompanyAddress", parent=base["Normal"], fontSize=9, alignment=1),
    )
    gstin_para = Paragraph(
        f"<b>GSTIN: {_text(BRAND['gstin'])}</b>",
        ParagraphStyle("Gstin", parent=base["Normal"], fontSize=9, alignment=1),
    )

    if logo:
        header_data = [[logo, [name_para, Spacer(1, 2), address_para, Spacer(1, 2), gstin_para]]]
        col_widths = [60, CONTENT_W - 60]
    else:
        header_data = [[[name_para, Spacer(1, 2), address_para, Spacer(1, 2), gstin_para]]]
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



def generate_expense_invoice(db: Session, expense_id: int, generated_by_name: str = "") -> bytes:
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

    # 3. Invoice meta grid
    inv_date = _fmt_date(expense.invoice_date or expense.created_at.date())
    half = CONTENT_W / 2

    # Place of Supply: city, state from site
    city = _text(getattr(expense.site, "city", None))
    state = _text(getattr(expense.site, "state", None))
    place_of_supply_parts = [p for p in [city, state] if p != "-"]
    place_of_supply = ", ".join(place_of_supply_parts) if place_of_supply_parts else "-"

    def _cell(label: str, value: str) -> Paragraph:
        return Paragraph(f"<b>{label}:</b> {value}", small)

    meta_rows = [
        [_cell("Invoice No", _text(expense.expense_number)),
         _cell("Site", f"{_text(expense.site.name)} ({_text(expense.site.site_code)})")],
        [_cell("Invoice Date", inv_date),
         _cell("Supplier", _text(expense.supplier.name))],
        [_cell("Supplier GSTIN", _text(expense.supplier.gstin)),
         _cell("Category", _text(expense.category.name))],
        [_cell("Place of Supply", place_of_supply),
         _cell("Bill To", _text(expense.recipient_name or BRAND["name"]))],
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
    # Columns: Sr.No | Description | Qty | Rate | Amount
    c0 = 25
    c2 = 38
    c3 = 58
    c4 = 62
    c1 = CONTENT_W - c0 - c2 - c3 - c4
    col_w = [c0, c1, c2, c3, c4]

    header_row = [
        Paragraph("<b>Sr.</b>", small_bold),
        Paragraph("<b>Description</b>", small_bold),
        Paragraph("<b>Qty</b>", small_bold),
        Paragraph("<b>Rate</b>", small_bold),
        Paragraph("<b>Amount</b>", small_bold),
    ]
    rows = [header_row]
    right_small = ParagraphStyle("TableRight", parent=small, alignment=2)
    for idx, item in enumerate(expense.items, 1):
        rows.append([
            str(idx),
            Paragraph(_text(item.item_name), small),
            Paragraph(_quantity(item.quantity), right_small),
            Paragraph(_money(item.unit_price), right_small),
            Paragraph(_money(item.line_total), right_small),
        ])

    if Decimal(str(expense.additional_charges or 0)) > 0:
        rows.append(["", Paragraph("Additional Charges", small), "", "", _money(expense.additional_charges)])

    rows.append([
        "", Paragraph("<b>TOTAL</b>", small_bold), "",
        "", Paragraph(f"<b>{_money(expense.total_amount)}</b>", small_bold),
    ])

    items_table = Table(rows, colWidths=col_w, repeatRows=1, splitByRow=1)
    items_table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), UNICODE_FONT),
        ("BACKGROUND", (0, 0), (-1, 0), HEADER_BLUE),
        ("GRID", (0, 0), (-1, -1), 0.5, BLACK),
        ("ALIGN", (0, 0), (0, -1), "CENTER"),
        ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("BACKGROUND", (0, -1), (-1, -1), ROW_LIGHT),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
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

    story.append(Spacer(1, 6))

    # 7. Footer â€” 2 columns matching the reference screenshot:
    #    Left  col: Bank Details (top) | Terms & Conditions (bottom)
    #    Right col: Certified text + FOR line (top) | Authorised Signatory (bottom)
    #    Below that: Common Seal (left) | Authorised Signatory label (right)
    #
    # We build it as a 2-col x 4-row table:
    #   row0: Bank Details header  | Certified text
    #   row1: (blank â€” bank body)  | FOR M/S ... line
    #   row2: Terms & Conditions   | (blank)
    #   row3: Common Seal          | Authorised Signatory

    fw = CONTENT_W / 2
    cert_style  = ParagraphStyle("FooterCert",  parent=small,      alignment=2)  # right-align
    for_style   = ParagraphStyle("FooterFor",   parent=small_bold, alignment=2)
    seal_style  = ParagraphStyle("FooterSeal",  parent=small_bold, alignment=1)  # center
    sig_style   = ParagraphStyle("FooterSig",   parent=small_bold, alignment=2)
    left_style  = ParagraphStyle("FooterLeft",  parent=small_bold, alignment=0)

    footer_data = [
        [
            Paragraph("<b>Bank Details</b>", left_style),
            Paragraph("Certified that the particulars given above are true and correct", cert_style),
        ],
        [
            "",
            Paragraph(f"<b>{_text(BRAND['for_line'])}</b>", for_style),
        ],
        [
            Paragraph("<b>Terms &amp; Conditions</b>", left_style),
            "",
        ],
        [
            Paragraph("<b>Common Seal</b>", seal_style),
            Paragraph("<b>Authorised Signatory</b>", sig_style),
        ],
    ]

    footer_table = Table(
        footer_data,
        colWidths=[fw, fw],
        rowHeights=[16, 16, 16, 44],
    )
    footer_table.setStyle(TableStyle([
        ("BOX",       (0, 0), (-1, -1), 0.5, BLACK),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, BLACK),
        ("BACKGROUND", (0, 0), (0, -1), ROW_LIGHT),   # left column shaded
        ("VALIGN",    (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING",  (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING",   (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING",(0, 0), (-1, -1), 4),
        # Left col: Bank Details spans rows 0-1; Terms spans rows 2-3
        ("SPAN", (0, 0), (0, 1)),
        ("SPAN", (0, 2), (0, 3)),
    ]))
    story.append(footer_table)

    # 8. Timestamp + generated-by line
    ts = _timestamp()
    story.append(Spacer(1, 4))
    story.append(Paragraph(f"Generated on: {ts}",
        ParagraphStyle("Timestamp", parent=small, textColor=colors.HexColor("#888888"), alignment=0)))
    if generated_by_name:
        story.append(Paragraph(f"By: {_text(generated_by_name)}",
            ParagraphStyle("GeneratedBy", parent=small, textColor=colors.HexColor("#888888"), alignment=0)))

    return _document(f"Expense Invoice {expense.expense_number}", story)


# â”€â”€ Payment Receipt â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

def generate_payment_receipt(db: Session, expense_id: int, payment_id: int, generated_by_name: str = "") -> bytes:
    expense = db.get(Expense, expense_id)
    payment = db.get(Payment, payment_id)
    if expense is None:
        raise LookupError("Expense not found")
    if payment is None or payment.expense_id != expense_id:
        raise LookupError("Payment not found")

    current_paid = get_total_paid(db, expense_id)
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

    # Receipt details â€” removed Reference Number and Previous Paid Amount
    half = CONTENT_W / 2

    def _cell(label: str, value: str) -> Paragraph:
        return Paragraph(f"<b>{label}:</b> {value}", small)

    mode_val = getattr(payment.payment_mode, "value", str(payment.payment_mode))
    detail_rows = [
        [_cell("Receipt Number", f"RCP-{payment.id:06d}"),
         _cell("Receipt Date", _fmt_date(payment.payment_date))],
        [_cell("Expense No", _text(expense.expense_number)),
         _cell("Site", _text(expense.site.name))],
        [_cell("Supplier / Payee", _text(expense.supplier.name)),
         _cell("Payment Date", _fmt_date(payment.payment_date))],
        [_cell("Payment Amount", _money(payment.amount)),
         _cell("Payment Method", _text(mode_val))],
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

    # Footer â€” 2-column, 3 rows
    story.append(Spacer(1, 10))
    cert_style = ParagraphStyle("FRight",   parent=small,      alignment=2)
    for_style  = ParagraphStyle("ForLine2", parent=small_bold, alignment=2)
    seal_style = ParagraphStyle("Seal2",    parent=small_bold, alignment=1)
    sig_style  = ParagraphStyle("Sig2",     parent=small_bold, alignment=2)

    fw = CONTENT_W / 2
    footer_rows = [
        ["", Paragraph("Certified that the particulars given above are true and correct", cert_style)],
        ["", Paragraph(f"<b>{_text(BRAND['for_line'])}</b>", for_style)],
        [Paragraph("<b>Common Seal</b>", seal_style),
         Paragraph("<b>Authorised Signatory</b>", sig_style)],
    ]
    footer_table = Table(footer_rows, colWidths=[fw, fw], rowHeights=[16, 16, 44])
    footer_table.setStyle(TableStyle([
        ("BOX",       (0, 0), (-1, -1), 0.5, BLACK),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, BLACK),
        ("VALIGN",    (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING",  (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING",   (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING",(0, 0), (-1, -1), 4),
        ("SPAN", (0, 0), (0, 1)),   # left blank spans rows 0-1
    ]))
    story.append(footer_table)

    # Timestamp + generated-by
    ts = _timestamp(getattr(payment, "created_at", None))
    story.append(Spacer(1, 4))
    story.append(Paragraph(f"Generated on: {ts}",
        ParagraphStyle("Timestamp2", parent=small, textColor=colors.HexColor("#888888"), alignment=0)))
    if generated_by_name:
        story.append(Paragraph(f"By: {_text(generated_by_name)}",
            ParagraphStyle("GeneratedBy2", parent=small, textColor=colors.HexColor("#888888"), alignment=0)))

    return _document(f"Payment Receipt RCP-{payment.id:06d}", story)
