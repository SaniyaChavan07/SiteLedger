import csv
import io
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape as xml_escape

from openpyxl import Workbook
from openpyxl.styles import Font
from reportlab.lib import colors
from reportlab.lib.fonts import addMapping
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

# ── Font registration ─────────────────────────────────────────────────────────
# NotoSansDevanagari covers the full Devanagari Unicode block, so site names,
# supplier names, and any other Marathi text render correctly instead of ■.

_FONT_DIR = Path(__file__).resolve().parents[1] / "fonts"
_DEVA_FONT = "NotoSansDevanagari"
_DEVA_BOLD = "NotoSansDevanagariBold"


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
            normal=_DEVA_FONT,
            bold=_DEVA_BOLD,
            italic=_DEVA_FONT,
            boldItalic=_DEVA_BOLD,
        )
        addMapping(_DEVA_FONT, 0, 0, _DEVA_FONT)
        addMapping(_DEVA_FONT, 1, 0, _DEVA_BOLD)


_register_fonts()

_DEVA_AVAILABLE = _DEVA_FONT in pdfmetrics.getRegisteredFontNames()
_CELL_FONT = _DEVA_FONT if _DEVA_AVAILABLE else "Helvetica"
_CELL_FONT_BOLD = _DEVA_BOLD if _DEVA_AVAILABLE else "Helvetica-Bold"


# ── Shared helpers ────────────────────────────────────────────────────────────

def _display_value(value: Any) -> str:
    """Convert any cell value to a plain string for CSV / XLSX."""
    if value is None:
        return ""
    if isinstance(value, Decimal):
        return f"{value:,.2f}"
    if isinstance(value, datetime):
        return value.strftime("%d-%b-%Y")
    if isinstance(value, date):
        return value.strftime("%d-%b-%Y")
    return str(value)


def _pdf_value(value: Any) -> str:
    """
    Convert a value to an XML-safe string for use inside ReportLab Paragraph markup.

    XML-escaping prevents the ReportLab XML parser from choking on ampersands,
    angle-brackets, or any other characters that appear in real data.
    """
    return xml_escape(_display_value(value))


def _headers_and_rows(data: list[dict[str, Any]]) -> tuple[list[str], list[list[str]]]:
    headers = list(dict.fromkeys(key for row in data for key in row))
    rows = [[_display_value(row.get(header)) for header in headers] for row in data]
    return headers, rows


# ── CSV export ────────────────────────────────────────────────────────────────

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
    # utf-8-sig adds a BOM so Excel opens the file with the correct encoding,
    # which is required for Devanagari characters to display properly.
    return stream.getvalue().encode("utf-8-sig")


# ── XLSX export ───────────────────────────────────────────────────────────────

def render_xlsx(data: list[dict[str, Any]], title: str, filters: dict[str, Any]) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Report"
    sheet.append([title])
    sheet["A1"].font = Font(bold=True, size=16)
    sheet.append(["Generated", datetime.now(timezone.utc).isoformat()])
    sheet.append(["Filters", ", ".join(f"{k}={v}" for k, v in filters.items()) or "None"])
    sheet.append([])
    headers, rows = _headers_and_rows(data)
    if headers:
        sheet.append(headers)
        for cell in sheet[sheet.max_row]:
            cell.font = Font(bold=True)
        for row in rows:
            sheet.append(row)
        # Auto-width: cap at 45 chars
        for index, header in enumerate(headers, start=1):
            col_values = [row[index - 1] for row in rows] if rows else []
            width = min(max(len(header), *(len(v) for v in col_values), 0) + 2, 45)
            sheet.column_dimensions[sheet.cell(1, index).column_letter].width = width
    sheet.append([])
    stream = io.BytesIO()
    workbook.save(stream)
    return stream.getvalue()


# ── PDF export ────────────────────────────────────────────────────────────────

def _page_number(canvas, document) -> None:
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.drawRightString(document.pagesize[0] - 15 * mm, 10 * mm, f"Page {document.page}")
    canvas.restoreState()


def render_pdf(data: list[dict[str, Any]], title: str, filters: dict[str, Any]) -> bytes:
    stream = io.BytesIO()
    styles = getSampleStyleSheet()
    document = SimpleDocTemplate(
        stream,
        pagesize=landscape(A4),
        leftMargin=12 * mm,
        rightMargin=12 * mm,
        topMargin=12 * mm,
        bottomMargin=15 * mm,
        title=title,
    )

    # Title and metadata paragraphs use the Devanagari font so any Marathi
    # text in the title or filter values also renders correctly.
    title_style = ParagraphStyle(
        "RptTitle",
        parent=styles["Title"],
        fontName=_CELL_FONT_BOLD,
    )
    normal_style = ParagraphStyle(
        "RptNormal",
        parent=styles["Normal"],
        fontName=_CELL_FONT,
    )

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

        # Column width: use the Devanagari font for measurement so Marathi
        # characters (which are wider than ASCII) get enough space.
        measure_font = _CELL_FONT if _DEVA_AVAILABLE else "Helvetica"
        measure_font_bold = _CELL_FONT_BOLD if _DEVA_AVAILABLE else "Helvetica-Bold"

        desired_widths = []
        for index, header in enumerate(headers):
            content_width = max(
                [stringWidth(header, measure_font_bold, 7)]
                + [stringWidth(row[index], measure_font, 7) for row in rows]
            )
            desired_widths.append(max(content_width + 10, 45))

        total = sum(desired_widths)
        scale = page_width / total
        if scale < 1:
            widths = [max(32, w * scale) for w in desired_widths]
            # Distribute any rounding remainder to the last column
            widths[-1] += page_width - sum(widths)
        else:
            widths = desired_widths

        cell_style = ParagraphStyle(
            "ReportCell",
            fontName=_CELL_FONT,
            fontSize=7,
            leading=9,
        )
        header_style = ParagraphStyle(
            "ReportHeader",
            parent=cell_style,
            fontName=_CELL_FONT_BOLD,
            textColor=colors.white,
        )

        # Wrap every value in the Devanagari font tag so the correct glyph
        # table is selected for each character — this is the key fix.
        def _p(text: str, style: ParagraphStyle) -> Paragraph:
            safe = xml_escape(text)
            if _DEVA_AVAILABLE:
                font = style.fontName
                markup = f'<font name="{font}">{safe}</font>'
            else:
                markup = safe
            return Paragraph(markup, style)

        table_data = [[_p(str(h), header_style) for h in headers]]
        table_data += [[_p(str(v), cell_style) for v in row] for row in rows]

        table = Table(table_data, repeatRows=1, colWidths=widths, splitByRow=1)
        table.setStyle(TableStyle([
            ("BACKGROUND",   (0, 0), (-1,  0), colors.HexColor("#1f2937")),
            ("GRID",         (0, 0), (-1, -1), 0.25, colors.grey),
            ("VALIGN",       (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING",  (0, 0), (-1, -1), 3),
            ("RIGHTPADDING", (0, 0), (-1, -1), 3),
            ("TOPPADDING",   (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING",(0, 0), (-1, -1), 3),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f3f4f6")]),
        ]))
        story.append(table)
    else:
        story.append(Paragraph("No matching records.", normal_style))

    story.append(Spacer(1, 6 * mm))
    document.build(story, onFirstPage=_page_number, onLaterPages=_page_number)
    return stream.getvalue()


# ── Dispatcher ────────────────────────────────────────────────────────────────

def render_export(
    format: str, data: list[dict[str, Any]], title: str, filters: dict[str, Any]
) -> bytes:
    if format == "csv":
        return render_csv(data, title, filters)
    if format == "xlsx":
        return render_xlsx(data, title, filters)
    if format == "pdf":
        return render_pdf(data, title, filters)
    raise ValueError(f"Unsupported export format: {format!r}")
