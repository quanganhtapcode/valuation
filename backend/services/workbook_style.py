"""The look of every Excel file we make: that of the financial statement workbooks."""
from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from backend.services.export_labels import localized
from backend.services.mark import BANNER_ROWS, banner

BLUE = PatternFill('solid', fgColor='00308C')
HEADER = Font(name='Calibri', size=12, bold=True, color='FFFFFF')
SUBHEADER = Font(name='Calibri', size=11, color='FFFFFF')
INFO = Font(name='Calibri', size=12)
BODY = Font(name='Calibri', size=11)
BOLD = Font(name='Calibri', size=11, bold=True)
LEFT = Alignment(horizontal='left', vertical='center')
CENTER = Alignment(horizontal='center', vertical='center')
WRAP = Alignment(horizontal='center', vertical='center', wrap_text=True)
NOTE = Alignment(horizontal='left', vertical='center', wrap_text=True)
CHILD = Alignment(horizontal='left', vertical='center', indent=2)
_SIDE = Side(style='thin', color='00308C')
BOX = Border(left=_SIDE, right=_SIDE, top=_SIDE, bottom=_SIDE)
LINE_HEIGHT = 16


def cell(sheet, value, font=BODY, *, fill=None, alignment=None, number=None, border=None):
    made = WriteOnlyCell(sheet, value)
    made.font = font
    if fill:
        made.fill = fill
    if alignment:
        made.alignment = alignment
    if number:
        made.number_format = number
    if border:
        made.border = border
    return made


def header_cell(sheet, value, font=HEADER, alignment=WRAP):
    return cell(sheet, value, font, fill=BLUE, alignment=alignment, border=BOX)


def today() -> str:
    return datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).strftime('%d/%m/%Y')


def info_block(sheet, rows: list[tuple[str, str | list[str]]], last_column: int) -> int:
    """The website's banner, blue labels with their values, then an empty row; a list takes one line an item. Returns the rows used."""
    last_column = max(2, last_column)
    rows = [(localized('Ngày xuất', 'Export date'), today()), *rows]
    banner(sheet)
    for index, (label, value) in enumerate(rows, start=BANNER_ROWS + 1):
        lines = value if isinstance(value, list) else [value]
        sheet.row_dimensions[index].height = LINE_HEIGHT * len(lines)
        sheet.append([header_cell(sheet, label, alignment=LEFT), cell(sheet, '\n'.join(lines), INFO, alignment=NOTE, border=BOX),
                      *(cell(sheet, None, border=BOX) for _ in range(3, last_column + 1))])
        if last_column > 2:
            sheet.merged_cells.add(f'B{index}:{get_column_letter(last_column)}{index}')
    sheet.append([])
    return BANNER_ROWS + len(rows) + 1


def print_wide(sheet) -> None:
    sheet.page_setup.orientation = 'landscape'
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    sheet.page_setup.fitToHeight = 0
