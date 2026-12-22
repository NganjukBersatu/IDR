"""Satu pintu berkas unduhan berbentuk tabel (Excel, CSV, PDF): kepala laporan, baris, format rupiah, dan jawaban unduhannya."""

import csv
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from io import BytesIO, StringIO
from typing import Literal

from fastapi import Response
from fpdf import FPDF
from fpdf.fonts import FontFace
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter

FileFormat = Literal["xlsx", "csv", "pdf"]
MEDIA_TYPES: dict[FileFormat, str] = {
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "csv": "text/csv; charset=utf-8",
    "pdf": "application/pdf",
}
# Titik koma dan tanda urutan byte: bentuk yang dibuka benar oleh Excel berpengaturan Indonesia.
CSV_DELIMITER = ";"
CSV_BYTE_ORDER_MARK = "\ufeff"
PDF_WIDE_COLUMNS = 6
PDF_MARGIN = 10
PDF_INDENT = "   "
PDF_INK = (30, 41, 59)
PDF_MUTED = (100, 116, 139)
PDF_PAGE = "Halaman {page} dari {{nb}}"
# Font bawaan PDF hanya memuat Latin-1, jadi tanda baca tipografis diganti padanannya.
PDF_REPLACEMENTS = str.maketrans({"\u2013": "-", "\u2014": "-", "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2022": "-", "\u2026": "...", "\u00a0": " "})
MAX_ROWS = 5000
MONEY_FORMAT = '"Rp" #,##0;[Red]-"Rp" #,##0'
DAY_FORMAT = "DD/MM/YYYY"
PERIOD = "Periode {start} sampai {end}"
ON_DAY = "Per {day}"
# Sel yang diawali tanda ini dibaca Excel sebagai rumus, jadi teks buatan pengguna diberi awalan teks.
FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


class TooManyRows(Exception):
    """Laporan memuat lebih banyak baris daripada batas ekspor."""


@dataclass(frozen=True, slots=True)
class Line:
    cells: tuple[object, ...]
    bold: bool = False
    indent: int = 0


@dataclass(frozen=True, slots=True)
class Table:
    sheet: str
    title: str
    caption: str
    header: tuple[str, ...]
    lines: Sequence[Line]
    widths: tuple[int, ...]
    # Nomor kolom (mulai 1) yang berisi rupiah.
    money_columns: frozenset[int]


def safe(label: str) -> str:
    return f"'{label}" if label.startswith(FORMULA_START) else label


def day_text(value: date) -> str:
    return f"{value:%d/%m/%Y}"


def period(start: date, end: date) -> str:
    """Rentang laporan berakhir eksklusif, jadi yang ditulis hari terakhirnya."""
    return PERIOD.format(start=day_text(start), end=day_text(end - timedelta(days=1)))


def on_day(day: date) -> str:
    return ON_DAY.format(day=day_text(day))


def table_workbook(table: Table, business_name: str) -> bytes:
    if len(table.lines) > MAX_ROWS:
        raise TooManyRows
    book = Workbook()
    sheet = book.active
    if sheet is None:
        raise TooManyRows
    sheet.title = table.sheet
    sheet.append([safe(business_name)])
    sheet["A1"].font = Font(bold=True, size=14)
    sheet.append([table.title])
    sheet.append([table.caption])
    sheet.append([])
    sheet.append(list(table.header))
    for cell in sheet[sheet.max_row]:
        cell.font = Font(bold=True)
    for line in table.lines:
        sheet.append([safe(cell) if isinstance(cell, str) else cell for cell in line.cells])
        row = sheet.max_row
        sheet.cell(row=row, column=1).alignment = Alignment(indent=line.indent)
        for column, cell in enumerate(line.cells, start=1):
            target = sheet.cell(row=row, column=column)
            if column in table.money_columns:
                target.number_format = MONEY_FORMAT
            elif isinstance(cell, date):
                target.number_format = DAY_FORMAT
            if line.bold:
                target.font = Font(bold=True)
    for column, width in enumerate(table.widths, start=1):
        sheet.column_dimensions[get_column_letter(column)].width = width
    output = BytesIO()
    book.save(output)
    return output.getvalue()


def _padded(table: Table, line: Line) -> list[object]:
    return [*line.cells, *([None] * (len(table.header) - len(line.cells)))]


def _plain_number(value: Decimal | int) -> str:
    """Angka tanpa pemisah ribuan dan berkoma desimal, supaya dibaca sebagai angka oleh Excel berpengaturan Indonesia."""
    if isinstance(value, int) or value == value.to_integral_value():
        return str(int(value))
    return f"{value:f}".replace(".", ",")


def _rupiah(value: Decimal | int) -> str:
    whole = int(Decimal(value).to_integral_value())
    grouped = f"{abs(whole):,}".replace(",", ".")
    return f"-Rp {grouped}" if whole < 0 else f"Rp {grouped}"


def _text(cell: object, *, money: bool, grouped: bool) -> str:
    if cell is None:
        return ""
    if isinstance(cell, date):
        return day_text(cell)
    if isinstance(cell, Decimal | int) and not isinstance(cell, bool):
        return _rupiah(cell) if money and grouped else _plain_number(cell)
    return safe(str(cell))


def table_csv(table: Table, business_name: str) -> bytes:
    out = StringIO()
    writer = csv.writer(out, delimiter=CSV_DELIMITER, lineterminator="\r\n")
    writer.writerow([safe(business_name)])
    writer.writerow([table.title])
    writer.writerow([table.caption])
    writer.writerow([])
    writer.writerow(table.header)
    for line in table.lines:
        writer.writerow([_text(cell, money=False, grouped=False) for cell in _padded(table, line)])
    return (CSV_BYTE_ORDER_MARK + out.getvalue()).encode("utf-8")


def _latin(label: str) -> str:
    return label.translate(PDF_REPLACEMENTS).encode("latin-1", "replace").decode("latin-1")


class _Page(FPDF):
    def footer(self) -> None:
        self.set_y(-12)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(*PDF_MUTED)
        self.cell(0, 5, PDF_PAGE.format(page=self.page_no()), align="C")


def table_pdf(table: Table, business_name: str) -> bytes:
    wide = len(table.header) > PDF_WIDE_COLUMNS
    pdf = _Page(orientation="L" if wide else "P", unit="mm", format="A4")
    pdf.alias_nb_pages()
    pdf.set_margins(PDF_MARGIN, PDF_MARGIN, PDF_MARGIN)
    pdf.set_auto_page_break(True, margin=15)
    pdf.add_page()
    pdf.set_text_color(*PDF_INK)
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 8, _latin(business_name), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 6, _latin(table.title), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(*PDF_MUTED)
    pdf.cell(0, 5, _latin(table.caption), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)
    pdf.set_text_color(*PDF_INK)
    pdf.set_font("Helvetica", "", 8 if wide else 9)
    numeric = {column for line in table.lines for column, cell in enumerate(line.cells, start=1) if isinstance(cell, Decimal | int) and not isinstance(cell, bool)}
    aligns = tuple("RIGHT" if column in table.money_columns or column in numeric else "LEFT" for column in range(1, len(table.header) + 1))
    bold = FontFace(emphasis="BOLD")
    with pdf.table(
        col_widths=table.widths, text_align=aligns, headings_style=FontFace(emphasis="BOLD", color=(255, 255, 255), fill_color=PDF_INK), line_height=5.5, borders_layout="HORIZONTAL_LINES"
    ) as grid:
        grid.row([_latin(label) for label in table.header])
        for line in table.lines:
            cells = [_latin(_text(cell, money=column in table.money_columns, grouped=True)) for column, cell in enumerate(_padded(table, line), start=1)]
            cells[0] = PDF_INDENT * line.indent + cells[0]
            grid.row(cells, style=bold if line.bold else None)
    return bytes(pdf.output())


def table_file(table: Table, business_name: str, file_format: FileFormat, stem: str) -> Response:
    """Satu tabel laporan menjadi unduhan dalam format yang diminta; stem adalah nama berkas tanpa akhiran."""
    if len(table.lines) > MAX_ROWS:
        raise TooManyRows
    match file_format:
        case "csv":
            content = table_csv(table, business_name)
        case "pdf":
            content = table_pdf(table, business_name)
        case _:
            content = table_workbook(table, business_name)
    headers = {"Content-Disposition": f'attachment; filename="{stem}.{file_format}"', "Cache-Control": "no-store"}
    return Response(content, media_type=MEDIA_TYPES[file_format], headers=headers)
