"""Market data as a workbook people can read, in the style of the financial statement files."""
from __future__ import annotations

import math
from datetime import date, datetime
from zoneinfo import ZoneInfo

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter

from backend.services.export_labels import localized
from backend.services.financial_export.statements import generic_worksheet_styles

HEADER_ROW = 8
DATES = {"date", "published_date", "time", "tradingDate", "trading_date", "public_date"}
TWO_DECIMALS = {"pe", "pb", "pe_ttm", "pb_ttm", "ttmPe", "ttmPb", "nav", "close", "open", "high", "low", "vnindex", "ema50"}
WIDTHS = {"title": 90, "name": 48, "name_en": 52, "organ_name": 48, "en_organ_name": 52, "series": 46,
          "sector": 30, "sector_en": 30, "viSector": 30, "enSector": 30, "exchange": 12, "minute": 12, "source": 27}
# Codes written out for readers; CSV and Stata keep the codes.
VALUES = {
    "quality_status": {"ok": ("Hợp lệ", "Valid"), "missing_ohlc": ("Thiếu giá", "Missing price"),
                       "nonpositive_ohlc": ("Giá bằng 0", "Zero price"), "outside_range": ("Giá ngoài biên độ", "Outside range"),
                       "invalid_volume": ("Sai khối lượng", "Invalid volume")},
    "event_type": {"news": ("Tin tức", "News"), "insider": ("Giao dịch nội bộ", "Insider trading"),
                   "agm": ("Đại hội cổ đông", "Shareholder meeting"), "dividend": ("Cổ tức", "Dividend"),
                   "other": ("Khác", "Other")},
}


def _unit(field: str) -> str:
    if field.endswith("_pct"):
        return " (%)"
    return " (VND)" if field.endswith("_vnd") else ""


def _number_format(field: str) -> str:
    return "#,##0.00" if field in TWO_DECIMALS or field.endswith(("_pct", "_points")) else "#,##0"


def _width(field: str, header: str) -> float:
    if field in WIDTHS:
        return WIDTHS[field]
    if field.startswith("icb_name"):
        return 30
    # Long headers wrap onto a second line.
    return max(16, min(24, len(header) * 0.75 + 4))


def write_market_workbook(target, *, title: str, source: str, note: str, fields: list[str], labels: dict[str, str],
                          rows: list, symbols: list[str], series: dict[str, tuple[str, str]] | None = None) -> None:
    """``series`` maps a symbol to its name and unit, shown in two extra columns after the symbol."""
    header_font, header_fill, body_font, header_alignment = generic_worksheet_styles(None)
    fields = list(fields)
    rows = [list(row) for row in rows]
    labels = dict(labels)
    if series and "symbol" in fields:
        at = fields.index("symbol")
        has_units = any(unit for _, unit in series.values())
        for row in rows:
            row[at + 1:at + 1] = series.get(row[at], ("", ""))[:2 if has_units else 1]
        fields[at + 1:at + 1] = ["series", "unit"][:2 if has_units else 1]
        labels.update(series=localized("Tên", "Name"), unit=localized("Đơn vị", "Unit"), symbol=localized("Mã", "Symbol"))
    if "date" in labels:
        labels["date"] = localized("Ngày", "Date")
    headers = [labels[field] + _unit(field) for field in fields]

    book = Workbook(write_only=True)
    sheet = book.create_sheet(localized("Dữ liệu", "Data"))
    sheet.freeze_panes = f"A{HEADER_ROW + 1}"
    sheet.auto_filter.ref = f"A{HEADER_ROW}:{get_column_letter(len(fields))}{HEADER_ROW + len(rows)}"
    sheet.page_setup.orientation = "landscape"
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    sheet.page_setup.fitToHeight = 0
    sheet.print_title_rows = f"{HEADER_ROW}:{HEADER_ROW}"
    widths = [_width(field, header) for field, header in zip(fields, headers)]
    if series:
        # Codes and names of series vary a lot in length; cut text would be unreadable.
        for index, field in enumerate(fields):
            if field in ("symbol", "series"):
                longest = max((len(str(row[index])) for row in rows), default=0)
                widths[index] = max(16, min(70, longest * (1.35 if field == "symbol" else 1.1) + 2))
    for index, width in enumerate(widths, start=1):
        sheet.column_dimensions[get_column_letter(index)].width = width
    lines = max(math.ceil(len(header) * 1.25 / width) for header, width in zip(headers, widths))
    sheet.row_dimensions[HEADER_ROW].height = 16 * max(2, lines) + 2

    def styled(owner, value, font, *, fill=None, alignment=None):
        cell = WriteOnlyCell(owner, value)
        cell.font = font
        if fill:
            cell.fill = fill
        if alignment:
            cell.alignment = alignment
        return cell

    day = next((index for index, field in enumerate(fields) if field in DATES), None)
    days = sorted({str(row[day])[:10] for row in rows if row[day]}) if day is not None else []
    shown = [date.fromisoformat(value).strftime("%d/%m/%Y") for value in (days[0], days[-1])] if days else []
    metadata = [
        (localized("Ngày xuất", "Export date"), datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).strftime("%d/%m/%Y")),
        (localized("Dữ liệu", "Dataset"), title),
        (localized("Mã", "Symbols"), ", ".join(symbols) or localized("Tất cả", "All")),
        (localized("Thời gian", "Period"), " – ".join(dict.fromkeys(shown)) or localized("Bản mới nhất", "Latest snapshot")),
        (localized("Nguồn", "Source"), source),
        (localized("Ghi chú", "Note"), note),
    ]
    left = Alignment(horizontal="left", vertical="center")
    for label, value in metadata:
        sheet.append([styled(sheet, label, header_font, fill=header_fill, alignment=left),
                      styled(sheet, value, Font(name="Calibri", size=12), alignment=left)])
    sheet.append([])
    sheet.append([styled(sheet, header, header_font, fill=header_fill, alignment=header_alignment) for header in headers])

    # Styling is the slow part of a large sheet, so each column styles one cell and refills it for every row.
    cells = []
    for field in fields:
        cell = styled(sheet, None, body_font)
        cell.number_format = "dd/mm/yyyy" if field in DATES else _number_format(field)
        if field in DATES or field in ("minute", "exchange", "board", "unit"):
            cell.alignment = Alignment(horizontal="center")
        cells.append(cell)
    texts = {index: {code: localized(*pair) for code, pair in VALUES[field].items()}
             for index, field in enumerate(fields) if field in VALUES}
    date_columns = {index for index, field in enumerate(fields) if field in DATES}
    for row in rows:
        for index, value in enumerate(row):
            if index in date_columns and value:
                value = date.fromisoformat(str(value)[:10])
            elif index in texts:
                value = texts[index].get(value, value)
            cells[index].value = value
            if isinstance(value, str):
                cells[index].data_type = "s"  # never a formula, whatever it starts with
        sheet.append(cells)

    guide = book.create_sheet(localized("Mô tả cột", "Columns"))
    guide.column_dimensions["A"].width, guide.column_dimensions["B"].width = 60, 32
    guide.append([styled(guide, text, header_font, fill=header_fill, alignment=header_alignment)
                  for text in (localized("Cột", "Column"), localized("Mã cột trong CSV và Stata", "Code in CSV and Stata"))])
    for field, header in zip(fields, headers):
        guide.append([styled(guide, header, body_font), styled(guide, "" if field in ("series", "unit") else field, body_font)])
    book.save(target)
