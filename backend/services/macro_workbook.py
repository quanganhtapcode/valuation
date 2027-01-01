"""Macro series as a workbook in the style of the financial statements: an overview, one table a frequency, charts.

Months, quarters and years run across with one indicator a row; days run down with one a column.
"""
from __future__ import annotations

from datetime import date
from itertools import groupby

from openpyxl import Workbook
from openpyxl.chart import LineChart, Reference, Series as ChartSeries
from openpyxl.chart.data_source import AxDataSource, StrRef
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.styles import Alignment
from openpyxl.utils import get_column_letter

from backend.services.export_labels import localized
from backend.services.macro_series import GROUP_NAMES, SERIES
from backend.services.workbook_style import (
    BODY, BOLD, CENTER, CHILD, LEFT, SUBHEADER, cell, header_cell, info_block, print_wide,
)

SHEETS = {'D': ('Theo ngày', 'Daily'), 'M': ('Theo tháng', 'Monthly'), 'Q': ('Theo quý', 'Quarterly'), 'Y': ('Theo năm', 'Yearly')}
RATES = {'%', '%/năm', '% GDP', '% GNI'}  # compared by difference, not by growth
MAX_CHARTS = 24
Points = dict[str, float]  # date -> value

_RIGHT = Alignment(horizontal='right', vertical='center')


def period_name(day: str, frequency: str) -> str:
    year, month = day[:4], int(day[5:7])
    return {'D': f'{day[8:10]}/{day[5:7]}/{year}', 'M': f'{month:02d}/{year}', 'Q': f'Q{(month + 2) // 3} {year}', 'Y': year}[frequency]


def name(code: str) -> str:
    """Without the frequency, which the sheet already says."""
    full = localized(SERIES[code].vi, SERIES[code].en)
    return full.rpartition(' · ')[0] or full


def unit(code: str) -> str:
    return localized(*SERIES[code].unit)


def _name_width(codes) -> float:
    return max(50.83, min(72, max(len(name(code)) for code in codes) * 1.02 + 5))


def _code_width(codes) -> float:
    return max(len(code) for code in codes) * 1.3 + 2


def number_format(values) -> str:
    """Two decimals for small numbers, none for large ones, the same along a series."""
    return '#,##0' if max((abs(value) for value in values), default=0) >= 10_000 else '#,##0.00'


def _year_before(points: Points, day: str, frequency: str) -> float | None:
    target = f'{int(day[:4]) - 1}{day[4:]}'
    if frequency != 'D':
        return next((points[past] for past in points if past[:7] == target[:7]), None)
    past = max((other for other in points if other <= target), default='')
    return points[past] if past and (date.fromisoformat(day) - date.fromisoformat(past)).days <= 373 else None


def write_macro_workbook(target, *, title: str, rows: list[tuple[str, str, float]],
                         history: list[tuple[str, str, float]] = ()) -> None:
    """``rows`` are (symbol, date, value); ``history`` has earlier ones, only for comparing with last year."""
    points: dict[str, Points] = {}
    for symbol, day, value in rows:
        points.setdefault(symbol, {})[day[:10]] = value
    earlier: dict[str, Points] = {}
    for symbol, day, value in (*history, *rows):
        earlier.setdefault(symbol, {})[day[:10]] = value
    codes = [code for code in SERIES if code in points]
    groups = {frequency: [code for code in codes if SERIES[code].frequency == frequency] for frequency in 'MQYD'}
    groups = {frequency: items for frequency, items in groups.items() if items}
    formats = {code: number_format(points[code].values()) for code in codes}

    book = Workbook(write_only=True)
    _overview(book, title, points, earlier, groups, formats)
    places = {}  # code -> (sheet, row or column, first and last position, header row)
    for frequency, items in groups.items():
        sheet = book.create_sheet(localized(*SHEETS[frequency]))
        days = sorted({day for code in items for day in points[code]})
        info = [(localized('Dữ liệu', 'Dataset'), f'{title} – {localized(*SHEETS[frequency]).lower()}'),
                (localized('Thời gian', 'Period'), _span(days, frequency))]
        write = _down if frequency == 'D' else _across
        places |= write(sheet, info, frequency, items, days, points, formats)
    _charts(book, places, points, formats)
    book.save(target)


def _span(days: list[str], frequency: str) -> str:
    return ' – '.join(dict.fromkeys(period_name(day, frequency) for day in (days[0], days[-1])))


def _notes(codes) -> list[str]:
    """Only what matters to the indicators in the file."""
    groups = {SERIES[code].group for code in codes}
    notes = [localized('So với cùng kỳ năm trước: % với số lượng, điểm % với tỷ lệ và lãi suất.',
                       'Against last year: % for amounts, percentage points for rates.'),
             localized('Ô trống là chưa có dữ liệu.', 'A blank cell means no data.')]
    if groups & {'prices', 'cpi'}:
        notes.append(localized('Chỉ số giá (CPI, PPI) có lúc đổi năm gốc.', 'Price indexes (CPI, PPI) are rebased at times.'))
    if 'partners' in groups:
        notes.append(localized('Xuất nhập khẩu theo từng nước thiếu số từ tháng 10/2024 đến giữa 2026.',
                               'Trade by partner country has no figures from October 2024 to mid-2026.'))
    return notes


def _overview(book, title, points, earlier, groups, formats) -> None:
    sheet = book.create_sheet(localized('Tổng quan', 'Overview'))
    codes = [code for items in groups.values() for code in items]
    for letter, width in zip('ABCDEFGHI', (_name_width(codes), 17.5, _code_width(codes), 14, 17.5, 14, 17.5, 17.5, 14)):
        sheet.column_dimensions[letter].width = width
    print_wide(sheet)
    days = [day for code in codes for day in points[code]]
    info = [(localized('Dữ liệu', 'Dataset'), title),
            (localized('Thời gian', 'Period'), _span([min(days), max(days)], 'D')),
            (localized('Ghi chú', 'Notes'), _notes(codes))]
    top = info_block(sheet, info, 9) + 1
    sheet.freeze_panes = f'B{top + 1}'
    sheet.print_title_rows = f'{top}:{top}'
    sheet.row_dimensions[top].height = 34
    sheet.append([header_cell(sheet, localized(*pair)) for pair in (
        ('Chỉ tiêu', 'Indicator'), ('Đơn vị', 'Unit'), ('Mã', 'Code'), ('Kỳ mới nhất', 'Latest period'), ('Giá trị', 'Value'),
        ('Kỳ trước', 'Period before'), ('Giá trị kỳ trước', 'Value before'), ('So với cùng kỳ', 'Against last year'), ('Dữ liệu từ', 'Data from'))])
    for frequency, items in groups.items():
        sheet.append([cell(sheet, localized(*SHEETS[frequency]), BOLD, alignment=LEFT)])
        for code in items:
            days = sorted(points[code])
            value = points[code][days[-1]]
            past = sorted(day for day in earlier[code] if day < days[-1])
            before = earlier[code][past[-1]] if past else None
            year_ago = _year_before(earlier[code], days[-1], frequency)
            change, change_format = None, '+0.00;-0.00;0.00'
            if year_ago is not None:
                if SERIES[code].unit[0] in RATES:
                    change, change_format = value - year_ago, localized('+0.00" điểm";-0.00" điểm";0.00" điểm"', '+0.00" pp";-0.00" pp";0.00" pp"')
                elif year_ago > 0 and value > 0:
                    change, change_format = value / year_ago - 1, '+0.0%;-0.0%;0.0%'
            sheet.append([
                cell(sheet, name(code), alignment=CHILD), cell(sheet, unit(code), alignment=CENTER), cell(sheet, code, alignment=LEFT),
                cell(sheet, period_name(days[-1], frequency), alignment=CENTER), cell(sheet, value, BOLD, number=formats[code]),
                cell(sheet, period_name(past[-1], frequency) if past else None, alignment=CENTER),
                cell(sheet, before, number=formats[code]), cell(sheet, change, number=change_format, alignment=_RIGHT),
                cell(sheet, period_name(days[0], frequency), alignment=CENTER)])


def _across(sheet, info, frequency, items, days, points, formats) -> dict:
    """One indicator a row under the name of its group, periods from left to right under their year."""
    last = 3 + len(days)
    for letter, width in zip('ABC', (_name_width(items), 17.5, _code_width(items))):
        sheet.column_dimensions[letter].width = width
    for index in range(4, last + 1):
        sheet.column_dimensions[get_column_letter(index)].width = 14
    print_wide(sheet)
    band = info_block(sheet, info, 3) + 1
    top = band + 1
    sheet.freeze_panes = f'D{top + 1}'
    sheet.print_title_cols, sheet.print_title_rows = 'A:C', f'{band}:{top}'
    sheet.row_dimensions[band].height = sheet.row_dimensions[top].height = 18

    # The upper row names the years, or just says that the columns are years.
    bands = [localized('Năm', 'Annual')] * len(days) if frequency == 'Y' else [int(day[:4]) for day in days]
    start = 4
    for _, same in groupby(bands):
        end = start + len(list(same)) - 1
        if end > start:
            sheet.merged_cells.add(f'{get_column_letter(start)}{band}:{get_column_letter(end)}{band}')
        start = end + 1
    headers = [localized(*pair) for pair in (('Chỉ tiêu', 'Indicator'), ('Đơn vị', 'Unit'), ('Mã', 'Code'))]
    for letter in 'ABC':
        sheet.merged_cells.add(f'{letter}{band}:{letter}{top}')
    sheet.append([header_cell(sheet, text) for text in (*headers, *bands)])
    sheet.append([header_cell(sheet, text) for text in (
        None, None, None, *(int(day[:4]) if frequency == 'Y' else period_name(day, frequency) for day in days))])

    places, row = {}, top
    for group, codes in groupby(items, key=lambda code: SERIES[code].group):
        sheet.append([cell(sheet, localized(*GROUP_NAMES[group]), BOLD, alignment=LEFT)])
        row += 1
        for code in codes:
            row += 1
            filled = [points[code].get(day) for day in days]
            sheet.append(_refill([cell(sheet, name(code), alignment=CHILD), cell(sheet, unit(code), alignment=CENTER),
                                  cell(sheet, code, alignment=LEFT)], cell(sheet, None, number=formats[code]), filled))
            own = [index for index, item in enumerate(filled, start=4) if item is not None]
            places[code] = (sheet, row, own[0], own[-1], top)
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


def _down(sheet, info, frequency, items, days, points, formats) -> dict:
    """One indicator a column, days from top to bottom."""
    sheet.column_dimensions['A'].width = 16
    for index, code in enumerate(items, start=2):
        sheet.column_dimensions[get_column_letter(index)].width = max(17.5, len(code) * 1.25 + 2)
    print_wide(sheet)
    # Enough columns for the name of the dataset.
    top = info_block(sheet, info, min(5, 1 + len(items))) + 1
    sheet.freeze_panes = f'B{top + 3}'
    sheet.print_title_rows = f'{top}:{top + 2}'
    widths = [sheet.column_dimensions[get_column_letter(index)].width for index in range(2, 2 + len(items))]
    lines = max(-(-len(name(code)) * 1.35 // width) for code, width in zip(items, widths))
    sheet.row_dimensions[top].height = 16 * max(2, lines) + 2
    sheet.append([header_cell(sheet, localized('Ngày', 'Date')), *(header_cell(sheet, name(code)) for code in items)])
    sheet.append([header_cell(sheet, localized('Đơn vị', 'Unit'), SUBHEADER), *(header_cell(sheet, unit(code), SUBHEADER) for code in items)])
    sheet.append([header_cell(sheet, localized('Mã', 'Code'), SUBHEADER), *(header_cell(sheet, code, SUBHEADER) for code in items)])
    day_cell = cell(sheet, None, alignment=CENTER, number='dd/mm/yyyy')
    shared = [cell(sheet, None, number=formats[code]) for code in items]
    columns = [points[code] for code in items]
    for day in days:
        day_cell.value = date.fromisoformat(day)
        row = [day_cell]
        for made, values in zip(shared, columns):
            if day in values:
                made.value = values[day]
                row.append(made)
            else:
                row.append(None)
        sheet.append(row)
    order = {day: row for row, day in enumerate(days, start=top + 3)}
    return {code: (sheet, column, order[min(points[code])], order[max(points[code])], None) for column, code in enumerate(items, start=2)}


def _charts(book, places, points, formats) -> None:
    """A line chart for each of the first indicators, reading the tables, so it follows edits there."""
    chosen = [code for code in places if len(points[code]) >= 6][:MAX_CHARTS]
    if not chosen:
        return
    sheet = book.create_sheet(localized('Biểu đồ', 'Charts'))
    sheet.sheet_view.showGridLines = False
    if len(chosen) < sum(len(points[code]) >= 6 for code in places):
        sheet.append([cell(sheet, localized(f'{MAX_CHARTS} chỉ tiêu đầu tiên.', f'The first {MAX_CHARTS} indicators.'), BODY)])
    for index, code in enumerate(chosen):
        owner, line, first, last, header = places[code]
        down = header is None
        if down:
            values = Reference(owner, min_col=line, min_row=first, max_row=last)
            labels = Reference(owner, min_col=1, min_row=first, max_row=last)
        else:
            values = Reference(owner, min_row=line, min_col=first, max_col=last)
            labels = Reference(owner, min_row=header, min_col=first, max_col=last)
        chart = LineChart()
        chart.title = f'{name(code)} ({unit(code)})'
        chart.title.tx.rich.p[0].r[0].rPr = _small_title()
        chart.title.overlay = False
        chart.height, chart.width, chart.legend = 7.2, 15.5, None
        series = ChartSeries(values, title=code)
        series.graphicalProperties = GraphicalProperties()
        series.graphicalProperties.line.solidFill, series.graphicalProperties.line.width = '00308C', 19050
        series.smooth = False
        chart.series.append(series)
        if down or SERIES[code].frequency == 'Y':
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
