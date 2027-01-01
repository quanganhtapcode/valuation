"""Macro series as a workbook laid out like a research desk's: an overview, one table a frequency, charts.

Months, quarters and years run across with one indicator a row; days run down with one a column.
"""
from __future__ import annotations

from datetime import date, datetime
import re
from zoneinfo import ZoneInfo

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.chart import LineChart, Reference, Series as ChartSeries
from openpyxl.chart.data_source import AxDataSource, StrRef
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from backend.services.export_labels import localized
from backend.services.macro_series import SERIES

SHEETS = {'D': ('Theo ngày', 'Daily'), 'M': ('Theo tháng', 'Monthly'), 'Q': ('Theo quý', 'Quarterly'), 'Y': ('Theo năm', 'Yearly')}
FREQUENCIES = {'D': ('Ngày', 'Daily'), 'M': ('Tháng', 'Monthly'), 'Q': ('Quý', 'Quarterly'), 'Y': ('Năm', 'Yearly')}
RATES = {'%', '%/năm', '% GDP', '% GNI'}  # compared by difference, not by growth
MAX_CHARTS = 24
Points = dict[str, tuple[float, str]]  # date -> (value, source)

_WHITE = Font(name='Calibri', size=11, bold=True, color='FFFFFF')
_BLUE = PatternFill('solid', fgColor='00308C')
_PALE = PatternFill('solid', fgColor='DCE6F5')
_BODY = Font(name='Calibri', size=11)
_BOLD = Font(name='Calibri', size=11, bold=True)
_MUTED = Font(name='Calibri', size=10, color='7F7F7F')
_TITLE = Font(name='Calibri', size=16, bold=True, color='00308C')
_LINE = Border(bottom=Side(style='hair', color='BFBFBF'))
_LEFT, _RIGHT, _CENTER = (Alignment(horizontal=side, vertical='center') for side in ('left', 'right', 'center'))
_WRAP = Alignment(horizontal='center', vertical='center', wrap_text=True)


def period_name(day: str, frequency: str) -> str:
    year, month = day[:4], int(day[5:7])
    return {'D': f'{day[8:10]}/{day[5:7]}/{year}', 'M': f'{month:02d}/{year}', 'Q': f'Q{(month + 2) // 3}/{year}', 'Y': year}[frequency]


def short_name(name: str) -> str:
    """Without the frequency, which the sheet already says."""
    return name.rpartition(' · ')[0] or name


def number_format(values) -> str:
    """Two decimals for small numbers, none for large ones, the same along a series."""
    return '#,##0' if max((abs(value) for value in values), default=0) >= 10_000 else '#,##0.00'


def _year_before(points: Points, day: str, frequency: str) -> float | None:
    target = f'{int(day[:4]) - 1}{day[4:]}'
    if frequency != 'D':
        return next((points[past][0] for past in points if past[:7] == target[:7]), None)
    # Markets may be closed that day, so the last value up to a week before counts.
    past = max((other for other in points if other <= target), default='')
    return points[past][0] if past and (date.fromisoformat(day) - date.fromisoformat(past)).days <= 373 else None


def write_macro_workbook(target, *, title: str, source: str, note: str, rows: list[tuple[str, str, float, str]],
                         history: list[tuple[str, str, float, str]] = ()) -> None:
    """``rows`` are (symbol, date, value, source); ``history`` has earlier ones, only for comparing with last year."""
    points: dict[str, Points] = {}
    for symbol, day, value, origin in rows:
        points.setdefault(symbol, {})[day[:10]] = (value, origin)
    earlier: dict[str, Points] = {}
    for symbol, day, value, origin in (*history, *rows):
        earlier.setdefault(symbol, {})[day[:10]] = (value, origin)
    codes = [code for code in SERIES if code in points]
    groups = {frequency: [code for code in codes if SERIES[code].frequency == frequency] for frequency in 'MQYD'}
    groups = {frequency: items for frequency, items in groups.items() if items}
    formats = {code: number_format(value for value, _ in points[code].values()) for code in codes}

    book = Workbook(write_only=True)

    def cell(sheet, value, font=_BODY, *, fill=None, alignment=None, number=None, border=None):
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

    def name(code):
        return localized(SERIES[code].vi, SERIES[code].en)

    _overview(book, cell, name, title, source, note, points, earlier, groups, formats)
    places = {}  # code -> (sheet, row or column, first and last position)
    for frequency, items in groups.items():
        sheet = book.create_sheet(localized(*SHEETS[frequency]))
        days = sorted({day for code in items for day in points[code]})
        write = _down if frequency == 'D' else _across
        places |= write(sheet, cell, name, frequency, items, days, points, formats)
    _charts(book, cell, name, places, points, formats)
    _sources(book, cell, name, codes, points)
    book.save(target)


def _print_wide(sheet) -> None:
    sheet.page_setup.orientation = 'landscape'
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    sheet.page_setup.fitToHeight = 0


def _overview(book, cell, name, title, source, note, points, earlier, groups, formats) -> None:
    sheet = book.create_sheet(localized('Tổng quan', 'Overview'))
    sheet.sheet_view.showGridLines = False
    longest = max(len(code) for code in points)
    for letter, width in zip('ABCDEFGHI', (longest * 1.3 + 2, 62, 18, 12, 16, 12, 16, 16, 24)):
        sheet.column_dimensions[letter].width = width
    _print_wide(sheet)
    today = datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).strftime('%d/%m/%Y')
    sheet.append([cell(sheet, title, _TITLE)])
    intro = (localized(f'Ngày xuất {today}. Nguồn: {source}.', f'Exported {today}. Source: {source}.'), *re.split(r'(?<=\.) ', note),
                 localized('Thay đổi so với cùng kỳ năm trước: % với số lượng, điểm % với tỷ lệ và lãi suất.',
                           'Change against the same period last year: % for amounts, percentage points for rates.'))
    for text in intro:
        sheet.append([cell(sheet, text, _MUTED)])
    headers = [localized(*pair) for pair in (
        ('Mã', 'Code'), ('Chỉ tiêu', 'Indicator'), ('Đơn vị', 'Unit'), ('Kỳ mới nhất', 'Latest period'), ('Giá trị', 'Value'),
        ('Kỳ trước', 'Period before'), ('Giá trị kỳ trước', 'Value before'), ('So với cùng kỳ', 'Against last year'), ('Nguồn', 'Source'))]
    row = 1 + len(intro)
    for frequency, items in groups.items():
        sheet.append([])
        sheet.append([cell(sheet, localized(*SHEETS[frequency]), Font(name='Calibri', size=13, bold=True, color='00308C'))])
        sheet.append([cell(sheet, header, _WHITE, fill=_BLUE, alignment=_WRAP) for header in headers])
        row += 3
        sheet.row_dimensions[row].height = 32
        for code in items:
            days = sorted(points[code])
            value, origin = points[code][days[-1]]
            past = sorted(day for day in earlier[code] if day < days[-1])
            before = earlier[code][past[-1]][0] if past else None
            year_ago = _year_before(earlier[code], days[-1], frequency)
            change, change_format = None, '+0.00;-0.00;0.00'
            if year_ago is not None:
                if SERIES[code].unit[0] in RATES:
                    change, change_format = value - year_ago, localized('+0.00" điểm";-0.00" điểm";0.00" điểm"', '+0.00" pp";-0.00" pp";0.00" pp"')
                elif year_ago > 0 and value > 0:
                    change, change_format = value / year_ago - 1, '+0.0%;-0.0%;0.0%'
            sheet.append([
                cell(sheet, code, _MUTED, border=_LINE), cell(sheet, short_name(name(code)), border=_LINE),
                cell(sheet, localized(*SERIES[code].unit), _MUTED, alignment=_CENTER, border=_LINE),
                cell(sheet, period_name(days[-1], frequency), alignment=_CENTER, border=_LINE),
                cell(sheet, value, _BOLD, number=formats[code], border=_LINE),
                cell(sheet, period_name(past[-1], frequency) if past else None, alignment=_CENTER, border=_LINE),
                cell(sheet, before, number=formats[code], border=_LINE),
                cell(sheet, change, number=change_format, alignment=_RIGHT, border=_LINE),
                cell(sheet, origin, _MUTED, border=_LINE)])
            row += 1


def _across(sheet, cell, name, frequency, items, days, points, formats) -> dict:
    """One indicator a row, periods from left to right."""
    sheet.freeze_panes = 'D2'
    _print_wide(sheet)
    sheet.print_title_cols, sheet.print_title_rows = 'A:C', '1:1'
    widths = [max(len(code) for code in items) * 1.3 + 2, min(64, max(len(short_name(name(code))) for code in items) * 1.02 + 3), 17]
    for index, width in enumerate(widths, start=1):
        sheet.column_dimensions[get_column_letter(index)].width = width
    for index in range(4, 4 + len(days)):
        sheet.column_dimensions[get_column_letter(index)].width = 13
    sheet.row_dimensions[1].height = 22
    sheet.append([cell(sheet, text, _WHITE, fill=_BLUE, alignment=_CENTER) for text in (
        localized('Mã', 'Code'), localized('Chỉ tiêu', 'Indicator'), localized('Đơn vị', 'Unit'),
        *(period_name(day, frequency) for day in days))])
    places = {}
    for row, code in enumerate(items, start=2):
        filled = [points[code][day][0] if day in points[code] else None for day in days]
        sheet.append(_refill([cell(sheet, code, _MUTED), cell(sheet, short_name(name(code))),
                              cell(sheet, localized(*SERIES[code].unit), _MUTED, alignment=_CENTER)],
                             cell(sheet, None, number=formats[code]), filled))
        own = [index for index, item in enumerate(filled, start=4) if item is not None]
        places[code] = (sheet, row, own[0], own[-1], False)
    return places


def _refill(head, shared, values):
    """``head``, then one styled cell with each value in turn. Styling is the slow part of a large sheet.

    The sheet writes each cell before asking for the next, so this must stay a generator.
    """
    yield from head
    for value in values:
        if value is None:
            yield None
        else:
            shared.value = value
            yield shared


def _down(sheet, cell, name, frequency, items, days, points, formats) -> dict:
    """One indicator a column, days from top to bottom."""
    sheet.freeze_panes = 'B4'
    _print_wide(sheet)
    sheet.print_title_rows = '1:3'
    sheet.column_dimensions['A'].width = 13
    for index in range(2, 2 + len(items)):
        sheet.column_dimensions[get_column_letter(index)].width = max(17, len(items[index - 2]) * 1.25 + 2)
    sheet.row_dimensions[1].height = 64
    sheet.append([cell(sheet, localized('Ngày', 'Date'), _WHITE, fill=_BLUE, alignment=_WRAP),
                  *(cell(sheet, name(code), _WHITE, fill=_BLUE, alignment=_WRAP) for code in items)])
    sheet.append([cell(sheet, localized('Đơn vị', 'Unit'), _MUTED, fill=_PALE, alignment=_CENTER),
                  *(cell(sheet, localized(*SERIES[code].unit), _MUTED, fill=_PALE, alignment=_CENTER) for code in items)])
    sheet.append([cell(sheet, localized('Mã', 'Code'), _MUTED, fill=_PALE, alignment=_CENTER),
                  *(cell(sheet, code, _MUTED, fill=_PALE, alignment=_CENTER) for code in items)])
    day_cell = cell(sheet, None, alignment=_CENTER, number='dd/mm/yyyy')
    shared = [cell(sheet, None, number=formats[code]) for code in items]
    columns = [points[code] for code in items]
    for day in days:
        day_cell.value = date.fromisoformat(day)
        row = [day_cell]
        for made, values in zip(shared, columns):
            if day in values:
                made.value = values[day][0]
                row.append(made)
            else:
                row.append(None)
        sheet.append(row)
    order = {day: row for row, day in enumerate(days, start=4)}
    return {code: (sheet, column, order[min(points[code])], order[max(points[code])], True) for column, code in enumerate(items, start=2)}


def _charts(book, cell, name, places, points, formats) -> None:
    """A line chart for each of the first indicators, reading the tables, so it follows edits there."""
    chosen = [code for code in places if len(points[code]) >= 6][:MAX_CHARTS]
    if not chosen:
        return
    sheet = book.create_sheet(localized('Biểu đồ', 'Charts'))
    sheet.sheet_view.showGridLines = False
    if len(chosen) < sum(len(points[code]) >= 6 for code in places):
        sheet.append([cell(sheet, localized(f'{MAX_CHARTS} chỉ tiêu đầu tiên.', f'The first {MAX_CHARTS} indicators.'), _MUTED)])
    for index, code in enumerate(chosen):
        owner, line, first, last, down = places[code]
        if down:
            values = Reference(owner, min_col=line, min_row=first, max_row=last)
            labels = Reference(owner, min_col=1, min_row=first, max_row=last)
        else:
            values = Reference(owner, min_row=line, min_col=first, max_col=last)
            labels = Reference(owner, min_row=1, min_col=first, max_col=last)
        chart = LineChart()
        chart.title = f'{short_name(name(code))} ({localized(*SERIES[code].unit)})'
        chart.title.tx.rich.p[0].r[0].rPr = _small_title()
        chart.title.overlay = False
        chart.height, chart.width, chart.legend = 7.2, 15.5, None
        series = ChartSeries(values, title=code)
        series.graphicalProperties = GraphicalProperties()
        series.graphicalProperties.line.solidFill, series.graphicalProperties.line.width = '00308C', 19050
        series.smooth = False
        chart.series.append(series)
        if down:
            chart.set_categories(labels)
        else:  # periods are text
            series.cat = AxDataSource(strRef=StrRef(f=str(labels)))
        chart.display_blanks = 'span'  # a day without a quote does not break the line
        # openpyxl hides both axes unless told otherwise.
        chart.x_axis.delete = chart.y_axis.delete = False
        chart.x_axis.tickLblPos = 'low'
        chart.x_axis.tickLblSkip = chart.x_axis.tickMarkSkip = max(1, (last - first + 1) // 8)
        chart.x_axis.number_format = 'mm/yyyy' if down else 'General'
        chart.y_axis.number_format = formats[code]
        chart.y_axis.majorGridlines.spPr = GraphicalProperties()
        chart.y_axis.majorGridlines.spPr.line.solidFill = 'E3E3E3'
        sheet.add_chart(chart, f"{'AJ'[index % 2]}{2 + index // 2 * 15}")


def _small_title():
    from openpyxl.drawing.text import CharacterProperties
    return CharacterProperties(sz=1100, b=True)


def _sources(book, cell, name, codes, points) -> None:
    sheet = book.create_sheet(localized('Nguồn', 'Sources'))
    sheet.freeze_panes = 'A2'
    for letter, width in zip('ABCDEFG', (30, 66, 20, 12, 13, 13, 60)):
        sheet.column_dimensions[letter].width = width
    sheet.append([cell(sheet, localized(*pair), _WHITE, fill=_BLUE, alignment=_CENTER) for pair in (
        ('Mã', 'Code'), ('Chỉ tiêu', 'Indicator'), ('Đơn vị', 'Unit'), ('Tần suất', 'Frequency'), ('Từ', 'From'), ('Đến', 'To'), ('Nguồn', 'Source'))])
    for code in codes:
        frequency = SERIES[code].frequency
        spans: dict[str, list[str]] = {}
        for day, (_, origin) in points[code].items():
            spans.setdefault(origin, []).append(day)
        days = sorted(points[code])
        origins = '; '.join(
            origin if len(spans) == 1 else f'{origin} ({period_name(min(own), frequency)} – {period_name(max(own), frequency)})'
            for origin, own in sorted(spans.items(), key=lambda item: min(item[1])))
        sheet.append([cell(sheet, code), cell(sheet, short_name(name(code))), cell(sheet, localized(*SERIES[code].unit)),
                      cell(sheet, localized(*FREQUENCIES[frequency])), cell(sheet, period_name(days[0], frequency), alignment=_CENTER),
                      cell(sheet, period_name(days[-1], frequency), alignment=_CENTER), cell(sheet, origins)])
