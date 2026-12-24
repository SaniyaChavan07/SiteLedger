import csv
import io
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape as xml_escape
from zoneinfo import ZoneInfo

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.fonts import addMapping
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

_FONT_DIR = Path(__file__).resolve().parents[1] / "fonts"
_DEVA_FONT = "NotoSansDevanagari"
_DEVA_BOLD = "NotoSansDevanagariBold"
_BACKEND_DIR = Path(__file__).resolve().parents[2]


def _register_fonts() -> None:
    regular = _FONT_DIR / "NotoSansDevanagari-Regular.ttf"
    bold = _FONT_DIR / "NotoSansDevanagari-Bold.ttf"
    if regular.is_file():
        pdfmetrics.registerFont(TTFont(_DEVA_FONT, str(regular)))
    if bold.is_file():
        pdfmetrics.registerFont(TTFont(_DEVA_BOLD, str(bold)))
    if regular.is_file() and bold.is_file():
        pdfmetrics.registerFontFamily(
            _DEVA_FONT,
            normal=_DEVA_FONT, bold=_DEVA_BOLD,
            italic=_DEVA_FONT, boldItalic=_DEVA_BOLD,
        )
        addMapping(_DEVA_FONT, 0, 0, _DEVA_FONT)
        addMapping(_DEVA_FONT, 1, 0, _DEVA_BOLD)


_register_fonts()

_DEVA_AVAILABLE = _DEVA_FONT in pdfmetrics.getRegisteredFontNames()
_CELL_FONT = _DEVA_FONT if _DEVA_AVAILABLE else "Helvetica"
_CELL_FONT_BOLD = _DEVA_BOLD if _DEVA_AVAILABLE else "Helvetica-Bold"

# ── Colour palette ────────────────────────────────────────────────────────────
_NAVY        = colors.HexColor("#1a2744")
_ORANGE      = colors.HexColor("#c8600a")
_LIGHT_BLUE  = colors.HexColor("#dce9f5")
_SUBTOTAL_BG = colors.HexColor("#e8f4e8")
_GRAND_BG    = _NAVY          # dark navy grand total row (not yellow)
_WHITE       = colors.white
_BLACK       = colors.black


# ── Shared value helpers ──────────────────────────────────────────────────────

def _display_value(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, Decimal):
        return f"{value:,.2f}"
    if isinstance(value, datetime):
        return value.strftime("%d-%b-%Y")
    if isinstance(value, date):
        return value.strftime("%d-%b-%Y")
    return str(value)


def _cell_str(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, Decimal):
        return f"\u20b9{value:,.2f}"
    return str(value)


def _money_str(value: Any) -> str:
    if value is None:
        return "Budget Not Set"
    try:
        d = Decimal(str(value))
        return f"\u20b9{d:,.2f}"
    except Exception:
        return str(value)


def _ist_timestamp() -> str:
    return datetime.now(ZoneInfo("Asia/Kolkata")).strftime("%d-%b-%Y %H:%M:%S IST")


def _headers_and_rows(data: list[dict[str, Any]]) -> tuple[list[str], list[list[str]]]:
    headers = list(dict.fromkeys(key for row in data for key in row))
    rows = [[_display_value(row.get(h)) for h in headers] for row in data]
    return headers, rows


# ── Legacy CSV ────────────────────────────────────────────────────────────────

def render_csv(data: list[dict[str, Any]], title: str, filters: dict[str, Any]) -> bytes:
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow([title])
    writer.writerow(["Generated", datetime.now(timezone.utc).isoformat()])
    writer.writerow(["Filters", ", ".join(f"{k}={v}" for k, v in filters.items()) or "None"])
    writer.writerow([])
    headers, rows = _headers_and_rows(data)
    if headers:
        writer.writerow(headers)
        writer.writerows(rows)
    writer.writerow([])
    return stream.getvalue().encode("utf-8-sig")


# ── Legacy XLSX ───────────────────────────────────────────────────────────────

def render_xlsx(data: list[dict[str, Any]], title: str, filters: dict[str, Any]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Report"
    ws.append([title])
    ws["A1"].font = Font(bold=True, size=16)
    ws.append(["Generated", datetime.now(timezone.utc).isoformat()])
    ws.append(["Filters", ", ".join(f"{k}={v}" for k, v in filters.items()) or "None"])
    ws.append([])
    headers, rows = _headers_and_rows(data)
    if headers:
        ws.append(headers)
        for cell in ws[ws.max_row]:
            cell.font = Font(bold=True)
        for row in rows:
            ws.append(row)
        for index, header in enumerate(headers, start=1):
            col_values = [row[index - 1] for row in rows] if rows else []
            width = min(max(len(header), *(len(v) for v in col_values), 0) + 2, 45)
            ws.column_dimensions[ws.cell(1, index).column_letter].width = width
    ws.append([])
    stream = io.BytesIO()
    wb.save(stream)
    return stream.getvalue()


# ── Legacy PDF ────────────────────────────────────────────────────────────────

def _page_number(canvas, document) -> None:
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.drawRightString(document.pagesize[0] - 15 * mm, 10 * mm, f"Page {document.page}")
    canvas.restoreState()


def render_pdf(data: list[dict[str, Any]], title: str, filters: dict[str, Any]) -> bytes:
    stream = io.BytesIO()
    styles = getSampleStyleSheet()
    document = SimpleDocTemplate(
        stream, pagesize=landscape(A4),
        leftMargin=12 * mm, rightMargin=12 * mm,
        topMargin=12 * mm, bottomMargin=15 * mm, title=title,
    )
    title_style = ParagraphStyle("RptTitle", parent=styles["Title"], fontName=_CELL_FONT_BOLD)
    normal_style = ParagraphStyle("RptNormal", parent=styles["Normal"], fontName=_CELL_FONT)
    story = [
        Paragraph(xml_escape(title), title_style),
        Paragraph(f"Generated: {datetime.now(timezone.utc).isoformat()}", normal_style),
        Paragraph(
            "Filters: " + (
                ", ".join(f"{xml_escape(str(k))}={xml_escape(str(v))}" for k, v in filters.items())
                or "None"
            ),
            normal_style,
        ),
        Spacer(1, 8 * mm),
    ]
    headers, rows = _headers_and_rows(data)
    if headers:
        page_width = landscape(A4)[0] - 24 * mm
        desired_widths = []
        for index, header in enumerate(headers):
            content_width = max(
                [stringWidth(header, _CELL_FONT_BOLD, 7)]
                + [stringWidth(row[index], _CELL_FONT, 7) for row in rows]
            )
            desired_widths.append(max(content_width + 10, 45))
        total = sum(desired_widths)
        scale = page_width / total
        if scale < 1:
            widths = [max(32, w * scale) for w in desired_widths]
            widths[-1] += page_width - sum(widths)
        else:
            widths = desired_widths
        cell_style = ParagraphStyle("ReportCell", fontName=_CELL_FONT, fontSize=7, leading=9)
        header_style = ParagraphStyle("ReportHeader", parent=cell_style,
                                      fontName=_CELL_FONT_BOLD, textColor=colors.white)

        def _p(text: str, style: ParagraphStyle) -> Paragraph:
            safe = xml_escape(text)
            if _DEVA_AVAILABLE:
                return Paragraph(f'<font name="{style.fontName}">{safe}</font>', style)
            return Paragraph(safe, style)

        table_data = [[_p(str(h), header_style) for h in headers]]
        table_data += [[_p(str(v), cell_style) for v in row] for row in rows]
        table = Table(table_data, repeatRows=1, colWidths=widths, splitByRow=1)
        table.setStyle(TableStyle([
            ("BACKGROUND",    (0, 0), (-1,  0), colors.HexColor("#1f2937")),
            ("GRID",          (0, 0), (-1, -1), 0.25, colors.grey),
            ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING",   (0, 0), (-1, -1), 3),
            ("RIGHTPADDING",  (0, 0), (-1, -1), 3),
            ("TOPPADDING",    (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f3f4f6")]),
        ]))
        story.append(table)
    else:
        story.append(Paragraph("No matching records.", normal_style))
    story.append(Spacer(1, 6 * mm))
    document.build(story, onFirstPage=_page_number, onLaterPages=_page_number)
    return stream.getvalue()


def render_export(format: str, data: list[dict[str, Any]], title: str, filters: dict[str, Any]) -> bytes:
    if format == "csv":
        return render_csv(data, title, filters)
    if format == "xlsx":
        return render_xlsx(data, title, filters)
    if format == "pdf":
        return render_pdf(data, title, filters)
    raise ValueError(f"Unsupported export format: {format!r}")


# ═══════════════════════════════════════════════════════════════════════════════
# V2 enhanced report exports  (reference template layout)
# ═══════════════════════════════════════════════════════════════════════════════

_HEADER_LABELS: dict[str, str] = {
    "sr_no": "Sr. No.", "exp_id": "Exp_ID", "exp_date": "Exp_Date",
    "site_name": "Site Name (Site ID)", "paid_to": "Paid To (Supplier)",
    "category": "Category", "total_expense": "Total Expense",
    "paid_expense": "Paid Expense", "outstanding_amount": "Outstanding Amount",
    "site_created_date": "Site Created Date", "address": "Address",
    "total_budget": "Total Budget", "remaining_budget": "Remaining Budget",
    "over_budget_by": "Over Budget By", "total_expense_amount": "Total Expense Amount",
    "paid_expenses": "Paid Expenses", "site_status": "Site Status",
    "supplier_name": "Supplier Name", "expense_category": "Expense Category",
    "paid_amount": "Paid Amount", "month": "Month",
    "expense_count": "Expense Count", "monthly_expenses": "Monthly Expenses",
    "payment_count": "Payment Count", "monthly_payments": "Monthly Payments",
    "net_change_in_outstanding": "Net Change", "closing_outstanding": "Closing Outstanding",
    "payment_id": "Payment ID", "payment_date": "Payment Date",
    "expense_id": "Expense ID", "payment_method": "Payment Method",
    "payment_amount": "Payment Amount",
}

_MONEY_COLS: frozenset[str] = frozenset({
    "total_expense", "paid_expense", "outstanding_amount",
    "total_budget", "remaining_budget", "over_budget_by",
    "total_expense_amount", "paid_expenses", "paid_amount",
    "monthly_expenses", "monthly_payments", "net_change_in_outstanding",
    "closing_outstanding", "payment_amount",
})

_SKIP_KEYS: frozenset[str] = frozenset({"_row_type", "_site_id"})

_SUMMARY_LABELS: dict[str, str] = {
    "expense_wise":       "Financial Summary",
    "site_wise":          "Site Summary",
    "site_detail":        "Site Summary",
    "supplier_wise":      "Supplier Summary",
    "general_financial":  "Monthly Summary",
    "payment_history_v2": "Payment Summary",
}


def _logo_image(height_pt: float):
    from app.core.brand import BRAND
    logo_path = (_BACKEND_DIR / BRAND["logo_path"]).resolve()
    if logo_path.is_file():
        return Image(str(logo_path), width=height_pt * 0.75, height=height_pt, kind="proportional")
    return None


def _footer_cb(prepared_by: str):
    ts = _ist_timestamp()

    def _draw(canvas, doc):
        canvas.saveState()
        canvas.setFont(_CELL_FONT, 7)
        w = doc.pagesize[0]
        canvas.drawString(12 * mm, 8 * mm,
                          f"Prepared By: {prepared_by}    Generated On: {ts}")
        canvas.drawRightString(w - 12 * mm, 8 * mm, f"Page {doc.page}")
        canvas.restoreState()

    return _draw


def _p(text: str, style: ParagraphStyle) -> Paragraph:
    safe = xml_escape(str(text))
    if _DEVA_AVAILABLE:
        return Paragraph(f'<font name="{style.fontName}">{safe}</font>', style)
    return Paragraph(safe, style)


def _build_v2_pdf(
    report_type: str, report_data: dict,
    title: str, filters: dict, prepared_by: str,
) -> bytes:
    from app.core.brand import BRAND

    stream = io.BytesIO()
    page_w = landscape(A4)[0]
    content_w = page_w - 24 * mm

    doc = SimpleDocTemplate(
        stream, pagesize=landscape(A4),
        leftMargin=12 * mm, rightMargin=12 * mm,
        topMargin=12 * mm, bottomMargin=18 * mm, title=title,
    )
    styles = getSampleStyleSheet()

    # ── Styles ────────────────────────────────────────────────────────────────
    co_name_s = ParagraphStyle("CoName", parent=styles["Normal"],
                               fontName=_CELL_FONT_BOLD, fontSize=14,
                               alignment=1, textColor=_NAVY)
    co_addr_s = ParagraphStyle("CoAddr", parent=styles["Normal"],
                               fontName=_CELL_FONT, fontSize=9, alignment=1)
    title_s   = ParagraphStyle("RptTitle2", parent=styles["Normal"],
                               fontName=_CELL_FONT_BOLD, fontSize=12,
                               alignment=1, textColor=_WHITE)
    filter_s  = ParagraphStyle("RptFilter", parent=styles["Normal"],
                               fontName=_CELL_FONT, fontSize=8, alignment=1)
    sec_hdr_s = ParagraphStyle("SecHdr", parent=styles["Normal"],
                               fontName=_CELL_FONT_BOLD, fontSize=9,
                               textColor=_WHITE)
    lbl_s     = ParagraphStyle("SumLbl", parent=styles["Normal"],
                               fontName=_CELL_FONT, fontSize=8)
    val_s     = ParagraphStyle("SumVal", parent=styles["Normal"],
                               fontName=_CELL_FONT_BOLD, fontSize=9, alignment=2)
    cell_s    = ParagraphStyle("Cell", fontName=_CELL_FONT, fontSize=7, leading=9)
    hdr_s     = ParagraphStyle("Hdr", fontName=_CELL_FONT_BOLD, fontSize=7,
                               leading=9, textColor=_WHITE)
    right_s   = ParagraphStyle("Right", fontName=_CELL_FONT, fontSize=7,
                               leading=9, alignment=2)
    bold_r_s  = ParagraphStyle("BoldR", fontName=_CELL_FONT_BOLD, fontSize=7,
                               leading=9, alignment=2)

    story: list = []

    # ── Company header (logo left, name+address centre) ───────────────────────
    logo = _logo_image(55)
    name_para = _p(BRAND["name"].upper(), co_name_s)
    addr_para = _p(BRAND["address"], co_addr_s)
    if logo:
        hdr_data = [[logo, [name_para, Spacer(1, 2), addr_para]]]
        hdr_cols = [65, content_w - 65]
    else:
        hdr_data = [[[name_para, Spacer(1, 2), addr_para]]]
        hdr_cols = [content_w]
    hdr_tbl = Table(hdr_data, colWidths=hdr_cols)
    hdr_tbl.setStyle(TableStyle([
        ("BOX",          (0, 0), (-1, -1), 1,   _BLACK),
        ("VALIGN",       (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING",  (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING",   (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING",(0, 0), (-1, -1), 8),
    ]))
    story.append(hdr_tbl)
    story.append(Spacer(1, 3))

    # ── Report title bar (navy) ───────────────────────────────────────────────
    title_tbl = Table([[_p(title, title_s)]], colWidths=[content_w])
    title_tbl.setStyle(TableStyle([
        ("BACKGROUND",   (0, 0), (-1, -1), _NAVY),
        ("BOX",          (0, 0), (-1, -1), 1, _BLACK),
        ("TOPPADDING",   (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING",(0, 0), (-1, -1), 6),
    ]))
    story.append(title_tbl)
    story.append(Spacer(1, 2))

    # ── Period filter bar (light blue) ────────────────────────────────────────
    sd = filters.get("start_date", "All")
    ed = filters.get("end_date", "Present")
    period_str = f"Reporting Period: {sd}  to  {ed}"
    period_tbl = Table([[_p(period_str, filter_s)]], colWidths=[content_w])
    period_tbl.setStyle(TableStyle([
        ("BACKGROUND",   (0, 0), (-1, -1), _LIGHT_BLUE),
        ("BOX",          (0, 0), (-1, -1), 0.5, _BLACK),
        ("TOPPADDING",   (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING",(0, 0), (-1, -1), 4),
    ]))
    story.append(period_tbl)
    story.append(Spacer(1, 5))

    # ── Summary section ───────────────────────────────────────────────────────
    summary = report_data.get("summary", {})
    if summary:
        sec_label = _SUMMARY_LABELS.get(report_type, "Summary")
        sec_tbl = Table([[_p(sec_label, sec_hdr_s)]], colWidths=[content_w])
        sec_tbl.setStyle(TableStyle([
            ("BACKGROUND",   (0, 0), (-1, -1), _NAVY),
            ("BOX",          (0, 0), (-1, -1), 0.5, _BLACK),
            ("LEFTPADDING",  (0, 0), (-1, -1), 6),
            ("TOPPADDING",   (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING",(0, 0), (-1, -1), 4),
        ]))
        story.append(sec_tbl)

        items = list(summary.items())
        # 4-column layout: label | value | label | value
        # Column widths mirror the data table full width:
        # label cols get 35% each, value cols get 15% each
        lw = content_w * 0.35
        vw = content_w * 0.15
        sum_rows = []
        for i in range(0, len(items), 2):
            pair = items[i:i + 2]
            row = []
            for k, v in pair:
                row.append(_p(k.replace("_", " ").title(), lbl_s))
                row.append(_p(_cell_str(v), val_s))
            while len(row) < 4:
                row.append("")
            sum_rows.append(row)
        sum_tbl = Table(sum_rows, colWidths=[lw, vw, lw, vw])
        sum_tbl.setStyle(TableStyle([
            ("BACKGROUND",   (0, 0), (-1, -1), _LIGHT_BLUE),
            ("GRID",         (0, 0), (-1, -1), 0.5, _BLACK),
            ("VALIGN",       (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING",  (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING",   (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING",(0, 0), (-1, -1), 5),
            # value columns right-aligned
            ("ALIGN", (1, 0), (1, -1), "RIGHT"),
            ("ALIGN", (3, 0), (3, -1), "RIGHT"),
        ]))
        story.append(sum_tbl)
        story.append(Spacer(1, 6))

    # ── site_detail: multi-section layout ────────────────────────────────────
    if report_type == "site_detail":
        _append_site_detail_pdf(
            story, report_data, content_w,
            cell_s, hdr_s, right_s, bold_r_s, sec_hdr_s, lbl_s, val_s,
        )
        story.append(Spacer(1, 6 * mm))
        cb = _footer_cb(prepared_by)
        doc.build(story, onFirstPage=cb, onLaterPages=cb)
        return stream.getvalue()

    # ── Standard data table ───────────────────────────────────────────────────
    rows = report_data.get("rows", [])
    if not rows:
        story.append(_p("No matching records.", cell_s))
    else:
        hdrs = [k for k in rows[0].keys() if k not in _SKIP_KEYS]
        tbl_data = [[_p(_HEADER_LABELS.get(h, h.replace("_", " ").title()), hdr_s) for h in hdrs]]
        style_cmds = [
            ("BACKGROUND",   (0, 0), (-1, 0), _NAVY),
            ("GRID",         (0, 0), (-1, -1), 0.25, colors.grey),
            ("VALIGN",       (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING",  (0, 0), (-1, -1), 3),
            ("RIGHTPADDING", (0, 0), (-1, -1), 3),
            ("TOPPADDING",   (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING",(0, 0), (-1, -1), 3),
        ]
        for ri, row in enumerate(rows, 1):
            rt = row.get("_row_type", "detail")
            dr = []
            for h in hdrs:
                v = row.get(h)
                if h in _MONEY_COLS:
                    dr.append(_p(_money_str(v), bold_r_s if rt != "detail" else right_s))
                else:
                    dr.append(_p(_cell_str(v), cell_s))
            tbl_data.append(dr)
            if rt == "subtotal":
                style_cmds += [
                    ("BACKGROUND", (0, ri), (-1, ri), _SUBTOTAL_BG),
                    ("FONTNAME",   (0, ri), (-1, ri), _CELL_FONT_BOLD),
                ]
            elif ri % 2 == 0:
                style_cmds.append(("BACKGROUND", (0, ri), (-1, ri), colors.HexColor("#f3f4f6")))

        grand = report_data.get("grand_total") or report_data.get("totals")
        if grand:
            gt = []
            gt_bold_white = ParagraphStyle("GtW", fontName=_CELL_FONT_BOLD, fontSize=7,
                                           leading=9, textColor=_WHITE)
            gt_bold_white_r = ParagraphStyle("GtWR", fontName=_CELL_FONT_BOLD, fontSize=7,
                                             leading=9, textColor=_WHITE, alignment=2)
            for h in hdrs:
                v = grand.get(h)
                if h == "sr_no":
                    gt.append(_p("GRAND TOTAL", gt_bold_white))
                elif h in _MONEY_COLS and v is not None:
                    gt.append(_p(_money_str(v), gt_bold_white_r))
                elif v is not None:
                    gt.append(_p(_cell_str(v), gt_bold_white))
                else:
                    gt.append(_p("", gt_bold_white))
            tbl_data.append(gt)
            gri = len(tbl_data) - 1
            style_cmds += [
                ("BACKGROUND", (0, gri), (-1, gri), _NAVY),
                ("FONTNAME",   (0, gri), (-1, gri), _CELL_FONT_BOLD),
            ]

        desired = []
        for i, h in enumerate(hdrs):
            w = max(
                stringWidth(_HEADER_LABELS.get(h, h), _CELL_FONT_BOLD, 7),
                *[stringWidth(str(r.get(h) or ""), _CELL_FONT, 7) for r in rows],
            ) + 10
            desired.append(max(w, 28))
        total_w = sum(desired)
        # Always fill full content width — scale up or down as needed
        scale = content_w / total_w
        col_widths = [max(22, w * scale) for w in desired]
        col_widths[-1] += content_w - sum(col_widths)  # absorb rounding

        tbl = Table(tbl_data, colWidths=col_widths, repeatRows=1, splitByRow=1)
        tbl.setStyle(TableStyle(style_cmds))
        story.append(tbl)

    story.append(Spacer(1, 6 * mm))
    cb = _footer_cb(prepared_by)
    doc.build(story, onFirstPage=cb, onLaterPages=cb)
    return stream.getvalue()


def _build_v2_xlsx(
    report_type: str, report_data: dict,
    title: str, filters: dict, prepared_by: str,
) -> bytes:
    from app.core.brand import BRAND

    wb = Workbook()
    ws = wb.active
    ws.title = "Report"

    # ── Style helpers ─────────────────────────────────────────────────────────
    thin       = Side(style="thin", color="000000")
    bdr        = Border(left=thin, right=thin, top=thin, bottom=thin)
    navy_fill  = PatternFill("solid", fgColor="1A2744")
    lb_fill    = PatternFill("solid", fgColor="DCE9F5")
    sub_fill   = PatternFill("solid", fgColor="E8F4E8")
    grand_fill = navy_fill   # dark navy grand total (not yellow)
    alt_fill   = PatternFill("solid", fgColor="F3F4F6")
    bold_f     = Font(bold=True)
    white_hdr  = Font(bold=True, color="FFFFFF")
    navy_f     = Font(bold=True, color="1A2744", size=14)
    title_f    = Font(bold=True, size=12)
    orange_f   = Font(bold=True, color="C8600A")

    def _set_row(row_num: int, fill=None, font=None, border=False, align=None):
        for cell in ws[row_num]:
            if fill:   cell.fill   = fill
            if font:   cell.font   = font
            if border: cell.border = bdr
            if align:  cell.alignment = align

    # ── Company header block ──────────────────────────────────────────────────
    ws.append([BRAND["name"].upper()])
    ws["A1"].font = navy_f
    ws.append([BRAND["address"]])
    ws["A2"].font = Font(size=10)
    ws.append([])

    # Report title
    ws.append([title])
    ws.cell(ws.max_row, 1).font = title_f

    # Period
    sd = filters.get("start_date", "All")
    ed = filters.get("end_date", "Present")
    ws.append([f"Reporting Period: {sd}  to  {ed}"])
    ws.cell(ws.max_row, 1).font = orange_f

    # Prepared by / timestamp
    ws.append([f"Prepared By: {prepared_by}    Generated On: {_ist_timestamp()}"])
    ws.append([])

    # ── Summary block ─────────────────────────────────────────────────────────
    summary = report_data.get("summary", {})
    if summary:
        sec_label = _SUMMARY_LABELS.get(report_type, "Summary")
        ws.append([sec_label])
        sec_row = ws.max_row
        ws.cell(sec_row, 1).font = Font(bold=True, color="FFFFFF")
        ws.cell(sec_row, 1).fill = navy_fill
        ws.cell(sec_row, 1).alignment = Alignment(horizontal="left")

        for k, v in summary.items():
            label = k.replace("_", " ").title()
            display = _cell_str(v)
            ws.append([label, display])
            r = ws.max_row
            ws.cell(r, 1).font = bold_f
            ws.cell(r, 1).fill = lb_fill
            ws.cell(r, 2).fill = lb_fill
            ws.cell(r, 1).border = bdr
            ws.cell(r, 2).border = bdr
            ws.cell(r, 2).alignment = Alignment(horizontal="right")
        ws.append([])

    # ── site_detail: multi-section layout ────────────────────────────────────
    if report_type == "site_detail":
        _append_site_detail_xlsx(
            ws, report_data, navy_fill, lb_fill, sub_fill, grand_fill,
            alt_fill, bold_f, white_hdr, bdr,
        )
        stream = io.BytesIO()
        wb.save(stream)
        return stream.getvalue()

    # ── Standard data table ───────────────────────────────────────────────────
    rows = report_data.get("rows", [])
    if not rows:
        ws.append(["No matching records."])
    else:
        hdrs = [k for k in rows[0].keys() if k not in _SKIP_KEYS]
        hdr_labels = [_HEADER_LABELS.get(h, h.replace("_", " ").title()) for h in hdrs]

        # Header row
        ws.append(hdr_labels)
        hdr_row_num = ws.max_row
        for cell in ws[hdr_row_num]:
            cell.font      = white_hdr
            cell.fill      = navy_fill
            cell.border    = bdr
            cell.alignment = Alignment(horizontal="center", wrap_text=True)
        ws.freeze_panes = ws.cell(hdr_row_num + 1, 1)

        # Data rows
        for row in rows:
            rt = row.get("_row_type", "detail")
            ws.append([_cell_str(row.get(h)) for h in hdrs])
            cur = ws.max_row
            for ci, cell in enumerate(ws[cur], 1):
                cell.border = bdr
                h = hdrs[ci - 1]
                if rt == "subtotal":
                    cell.fill = sub_fill
                    cell.font = bold_f
                elif cur % 2 == 0:
                    cell.fill = alt_fill
                if h in _MONEY_COLS:
                    cell.alignment = Alignment(horizontal="right")

        # Grand total row
        grand = report_data.get("grand_total") or report_data.get("totals")
        if grand:
            gt_vals = []
            for h in hdrs:
                if h == "sr_no":
                    gt_vals.append("GRAND TOTAL")
                else:
                    v = grand.get(h)
                    gt_vals.append(_cell_str(v) if v is not None else "")
            ws.append(gt_vals)
            gt_row_num = ws.max_row
            for ci, cell in enumerate(ws[gt_row_num], 1):
                cell.font   = white_hdr
                cell.fill   = grand_fill
                cell.border = bdr
                if hdrs[ci - 1] in _MONEY_COLS:
                    cell.alignment = Alignment(horizontal="right")

        # Column widths
        for ci, h in enumerate(hdrs, 1):
            label = _HEADER_LABELS.get(h, h)
            max_len = max(
                len(label),
                *(len(_cell_str(r.get(h))) for r in rows),
            ) + 2
            ws.column_dimensions[get_column_letter(ci)].width = min(max_len, 42)

    stream = io.BytesIO()
    wb.save(stream)
    return stream.getvalue()


# ── site_detail section helpers ──────────────────────────────────────────────

_SITE_INFO_LABELS: dict[str, str] = {
    "site_code": "Site Code", "site_type": "Site Type", "status": "Status",
    "client_name": "Client / Owner", "address": "Address", "city": "City",
    "state": "State", "pin_code": "PIN Code", "start_date": "Start Date",
    "expected_completion_date": "Expected Completion", "description": "Description",
}

_SITE_FINANCIAL_MONEY: frozenset[str] = frozenset({
    "budget", "total_expenses", "total_paid", "outstanding",
    "remaining_budget", "over_budget_amount",
})

_EXPENSE_COLS = ["sr_no", "exp_id", "exp_date", "paid_to", "category",
                 "total_expense", "paid_expense", "outstanding_amount"]
_PAYMENT_COLS = ["sr_no", "payment_id", "payment_date", "expense_id",
                 "payment_method", "payment_amount"]


def _pdf_data_table(
    rows: list[dict], hdrs: list[str], grand: dict | None,
    content_w: float, cell_s, hdr_s, right_s, bold_r_s,
) -> "Table":
    """Build a styled PDF data table for a list of rows."""
    tbl_data = [[_p(_HEADER_LABELS.get(h, h.replace("_", " ").title()), hdr_s) for h in hdrs]]
    style_cmds = [
        ("BACKGROUND",   (0, 0), (-1, 0), _NAVY),
        ("GRID",         (0, 0), (-1, -1), 0.25, colors.grey),
        ("VALIGN",       (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING",  (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING",   (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING",(0, 0), (-1, -1), 3),
    ]
    for ri, row in enumerate(rows, 1):
        dr = []
        for h in hdrs:
            v = row.get(h)
            dr.append(_p(_money_str(v) if h in _MONEY_COLS else _cell_str(v),
                         right_s if h in _MONEY_COLS else cell_s))
        tbl_data.append(dr)
        if ri % 2 == 0:
            style_cmds.append(("BACKGROUND", (0, ri), (-1, ri), colors.HexColor("#f3f4f6")))
    if grand:
        gt_bold_white = ParagraphStyle("GtW2", fontName=_CELL_FONT_BOLD, fontSize=7,
                                       leading=9, textColor=_WHITE)
        gt_bold_white_r = ParagraphStyle("GtWR2", fontName=_CELL_FONT_BOLD, fontSize=7,
                                         leading=9, textColor=_WHITE, alignment=2)
        gt = []
        for h in hdrs:
            v = grand.get(h)
            if h == "sr_no":
                gt.append(_p("GRAND TOTAL", gt_bold_white))
            elif h in _MONEY_COLS and v is not None:
                gt.append(_p(_money_str(v), gt_bold_white_r))
            else:
                gt.append(_p(_cell_str(v) if v is not None else "", gt_bold_white))
        tbl_data.append(gt)
        gri = len(tbl_data) - 1
        style_cmds += [
            ("BACKGROUND", (0, gri), (-1, gri), _NAVY),
            ("FONTNAME",   (0, gri), (-1, gri), _CELL_FONT_BOLD),
        ]
    desired = []
    for h in hdrs:
        w = max(
            stringWidth(_HEADER_LABELS.get(h, h), _CELL_FONT_BOLD, 7),
            *[stringWidth(str(r.get(h) or ""), _CELL_FONT, 7) for r in rows],
        ) + 10
        desired.append(max(w, 28))
    total_w = sum(desired)
    # Always fill full content width
    scale = content_w / total_w
    col_widths = [max(22, w * scale) for w in desired]
    col_widths[-1] += content_w - sum(col_widths)
    tbl = Table(tbl_data, colWidths=col_widths, repeatRows=1, splitByRow=1)
    tbl.setStyle(TableStyle(style_cmds))
    return tbl


def _append_site_detail_pdf(
    story: list, report_data: dict, content_w: float,
    cell_s, hdr_s, right_s, bold_r_s, sec_hdr_s, lbl_s, val_s,
) -> None:
    """Append site_detail sections (info, financial, expenses, payments) to story."""

    def _sec_bar(label: str):
        t = Table([[_p(label, sec_hdr_s)]], colWidths=[content_w])
        t.setStyle(TableStyle([
            ("BACKGROUND",   (0, 0), (-1, -1), _NAVY),
            ("BOX",          (0, 0), (-1, -1), 0.5, _BLACK),
            ("LEFTPADDING",  (0, 0), (-1, -1), 6),
            ("TOPPADDING",   (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING",(0, 0), (-1, -1), 4),
        ]))
        return t

    def _info_table(data: dict, label_map: dict) -> "Table":
        items = list(data.items())
        lw = content_w * 0.35
        vw = content_w * 0.15
        rows_data = []
        for i in range(0, len(items), 2):
            pair = items[i:i + 2]
            row = []
            for k, v in pair:
                row.append(_p(label_map.get(k, k.replace("_", " ").title()), lbl_s))
                row.append(_p(_cell_str(v), val_s))
            while len(row) < 4:
                row.append("")
            rows_data.append(row)
        t = Table(rows_data, colWidths=[lw, vw, lw, vw])
        t.setStyle(TableStyle([
            ("BACKGROUND",   (0, 0), (-1, -1), _LIGHT_BLUE),
            ("GRID",         (0, 0), (-1, -1), 0.5, _BLACK),
            ("VALIGN",       (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING",  (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING",   (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING",(0, 0), (-1, -1), 5),
            ("ALIGN", (1, 0), (1, -1), "RIGHT"),
            ("ALIGN", (3, 0), (3, -1), "RIGHT"),
        ]))
        return t

    # Site information
    site_info = report_data.get("site_info", {})
    if site_info:
        story.append(_sec_bar("Site Information"))
        story.append(_info_table(site_info, _SITE_INFO_LABELS))
        story.append(Spacer(1, 5))

    # Financial summary
    financial = report_data.get("financial_summary", {})
    if financial:
        story.append(_sec_bar("Financial Summary"))
        story.append(_info_table(financial, _HEADER_LABELS))
        story.append(Spacer(1, 5))

    # Expenses
    expenses = report_data.get("expenses", [])
    story.append(_sec_bar(f"Expenses ({len(expenses)})"))
    if expenses:
        story.append(_pdf_data_table(
            expenses, _EXPENSE_COLS,
            report_data.get("expense_grand_total"),
            content_w, cell_s, hdr_s, right_s, bold_r_s,
        ))
    else:
        story.append(_p("No expenses recorded.", cell_s))
    story.append(Spacer(1, 5))

    # Payments
    payments = report_data.get("payments", [])
    story.append(_sec_bar(f"Payments ({len(payments)})"))
    if payments:
        story.append(_pdf_data_table(
            payments, _PAYMENT_COLS,
            report_data.get("payment_grand_total"),
            content_w, cell_s, hdr_s, right_s, bold_r_s,
        ))
    else:
        story.append(_p("No payments recorded.", cell_s))


def _append_site_detail_xlsx(
    ws, report_data: dict,
    navy_fill, lb_fill, sub_fill, grand_fill, alt_fill,
    bold_f, white_hdr, bdr,
) -> None:
    """Append site_detail sections to an XLSX worksheet."""

    def _sec_header(label: str):
        ws.append([label])
        r = ws.max_row
        ws.cell(r, 1).font = Font(bold=True, color="FFFFFF")
        ws.cell(r, 1).fill = navy_fill
        ws.cell(r, 1).alignment = Alignment(horizontal="left")

    def _info_block(data: dict, label_map: dict):
        for k, v in data.items():
            label = label_map.get(k, k.replace("_", " ").title())
            ws.append([label, _cell_str(v)])
            r = ws.max_row
            ws.cell(r, 1).font = bold_f
            ws.cell(r, 1).fill = lb_fill
            ws.cell(r, 2).fill = lb_fill
            ws.cell(r, 1).border = bdr
            ws.cell(r, 2).border = bdr
            ws.cell(r, 2).alignment = Alignment(horizontal="right")
        ws.append([])

    def _data_table(rows: list[dict], hdrs: list[str], grand: dict | None):
        if not rows:
            ws.append(["No records."])
            ws.append([])
            return
        hdr_labels = [_HEADER_LABELS.get(h, h.replace("_", " ").title()) for h in hdrs]
        ws.append(hdr_labels)
        hdr_row_num = ws.max_row
        for cell in ws[hdr_row_num]:
            cell.font = white_hdr
            cell.fill = navy_fill
            cell.border = bdr
            cell.alignment = Alignment(horizontal="center", wrap_text=True)
        for row in rows:
            ws.append([_cell_str(row.get(h)) for h in hdrs])
            cur = ws.max_row
            for ci, cell in enumerate(ws[cur], 1):
                cell.border = bdr
                if cur % 2 == 0:
                    cell.fill = alt_fill
                if hdrs[ci - 1] in _MONEY_COLS:
                    cell.alignment = Alignment(horizontal="right")
        if grand:
            gt_vals = []
            for h in hdrs:
                if h == "sr_no":
                    gt_vals.append("GRAND TOTAL")
                else:
                    v = grand.get(h)
                    gt_vals.append(_cell_str(v) if v is not None else "")
            ws.append(gt_vals)
            gt_row_num = ws.max_row
            for ci, cell in enumerate(ws[gt_row_num], 1):
                cell.font = white_hdr
                cell.fill = grand_fill
                cell.border = bdr
                if hdrs[ci - 1] in _MONEY_COLS:
                    cell.alignment = Alignment(horizontal="right")
        # Column widths
        for ci, h in enumerate(hdrs, 1):
            label = _HEADER_LABELS.get(h, h)
            max_len = max(len(label), *(len(_cell_str(r.get(h))) for r in rows)) + 2
            ws.column_dimensions[get_column_letter(ci)].width = min(max_len, 42)
        ws.append([])

    site_info = report_data.get("site_info", {})
    if site_info:
        _sec_header("Site Information")
        _info_block(site_info, _SITE_INFO_LABELS)

    financial = report_data.get("financial_summary", {})
    if financial:
        _sec_header("Financial Summary")
        _info_block(financial, _HEADER_LABELS)

    expenses = report_data.get("expenses", [])
    _sec_header(f"Expenses ({len(expenses)})")
    _data_table(expenses, _EXPENSE_COLS, report_data.get("expense_grand_total"))

    payments = report_data.get("payments", [])
    _sec_header(f"Payments ({len(payments)})")
    _data_table(payments, _PAYMENT_COLS, report_data.get("payment_grand_total"))


# ── Public dispatcher ─────────────────────────────────────────────────────────

def render_v2_export(
    format: str, report_type: str, report_data: dict,
    title: str, filters: dict, prepared_by: str,
) -> bytes:
    if format == "pdf":
        return _build_v2_pdf(report_type, report_data, title, filters, prepared_by)
    if format == "xlsx":
        return _build_v2_xlsx(report_type, report_data, title, filters, prepared_by)
    raise ValueError(f"Unsupported v2 export format: {format!r}")
