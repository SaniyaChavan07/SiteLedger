import csv
import io
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Font
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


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


def _headers_and_rows(data: list[dict[str, Any]]) -> tuple[list[str], list[list[str]]]:
    headers = list(dict.fromkeys(key for row in data for key in row))
    rows = [[_display_value(row.get(header)) for header in headers] for row in data]
    return headers, rows


def render_csv(data: list[dict[str, Any]], title: str, filters: dict[str, Any]) -> bytes:
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow([title])
    writer.writerow(["Generated", datetime.now(timezone.utc).isoformat()])
    writer.writerow(["Filters", ", ".join(f"{key}={value}" for key, value in filters.items()) or "None"])
    writer.writerow([])
    headers, rows = _headers_and_rows(data)
    if headers:
        writer.writerow(headers)
        writer.writerows(rows)
    writer.writerow([])
    return stream.getvalue().encode("utf-8-sig")


def render_xlsx(data: list[dict[str, Any]], title: str, filters: dict[str, Any]) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Report"
    sheet.append([title])
    sheet["A1"].font = Font(bold=True, size=16)
    sheet.append(["Generated", datetime.now(timezone.utc).isoformat()])
    sheet.append(["Filters", ", ".join(f"{key}={value}" for key, value in filters.items()) or "None"])
    sheet.append([])
    headers, rows = _headers_and_rows(data)
    if headers:
        sheet.append(headers)
        for cell in sheet[sheet.max_row]:
            cell.font = Font(bold=True)
        for row in rows:
            sheet.append(row)
        for index, header in enumerate(headers, start=1):
            width = min(max(len(header), *(len(row[index - 1]) for row in rows) if rows else [0]) + 2, 45)
            sheet.column_dimensions[sheet.cell(1, index).column_letter].width = width
    sheet.append([])
    stream = io.BytesIO()
    workbook.save(stream)
    return stream.getvalue()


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
    story = [
        Paragraph(title, styles["Title"]),
        Paragraph(f"Generated: {datetime.now(timezone.utc).isoformat()}", styles["Normal"]),
        Paragraph(
            "Filters: " + (", ".join(f"{key}={value}" for key, value in filters.items()) or "None"),
            styles["Normal"],
        ),
        Spacer(1, 8 * mm),
    ]
    headers, rows = _headers_and_rows(data)
    if headers:
        page_width = landscape(A4)[0] - 24 * mm
        desired_widths = []
        for index, header in enumerate(headers):
            content_width = max(
                [stringWidth(header, "Helvetica-Bold", 7)]
                + [stringWidth(row[index], "Helvetica", 7) for row in rows]
            )
            desired_widths.append(max(content_width + 10, 45))
        scale = page_width / sum(desired_widths)
        if scale < 1:
            widths = [max(32, width * scale) for width in desired_widths]
            widths[-1] += page_width - sum(widths)
        else:
            widths = desired_widths

        cell_style = ParagraphStyle(
            "ReportCell",
            fontName="Helvetica",
            fontSize=7,
            leading=8,
        )
        header_style = ParagraphStyle(
            "ReportHeader",
            parent=cell_style,
            fontName="Helvetica-Bold",
            textColor=colors.white,
        )
        table_data = [[Paragraph(str(header), header_style) for header in headers]]
        table_data += [[Paragraph(str(value), cell_style) for value in row] for row in rows]
        table = Table(table_data, repeatRows=1, colWidths=widths, splitByRow=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f2937")),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 3),
            ("RIGHTPADDING", (0, 0), (-1, -1), 3),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f3f4f6")]),
        ]))
        story.append(table)
    else:
        story.append(Paragraph("No matching records.", styles["Normal"]))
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
    raise ValueError(f"Unsupported export format: {format}")
