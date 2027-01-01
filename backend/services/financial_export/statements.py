"""Financial statements written as CSV, Stata or styled worksheets."""

from backend.market_standard import metric_name
from backend.services.export_labels import localized, stata_labels, variable_labels
from backend.services.mark import banner, line
import io
import csv
import sqlite3
from datetime import datetime
from zoneinfo import ZoneInfo
from backend.services.financial_export.fields import (
    CSV_METADATA_HEADERS,
    database_financial_labels,
    export_fields,
    financial_labels,
    is_empty_financial_value,
    quote_identifier,
    workbook_rows,
)
from backend.services.financial_export.metrics import (
    STOCK_METRICS_NOTE_EN,
    STOCK_METRICS_NOTE_VI,
    metric_table,
    metric_unit,
)
from backend.services.financial_export.names import column_name, column_unit




def variable_rows(fields: list[str], labels: dict[str, str]) -> list[tuple[str, str, str, str]]:
    """(name, label, unit, Vietcap code) of each statement column."""
    return [(column_name(field), labels.get(field.lower(), field), column_unit(field), field.lower()) for field in fields]


def metric_variable_rows(fields: list[str]) -> list[tuple[str, str, str, str]]:
    labels = variable_labels(fields)
    return [(metric_name(field), labels[field], metric_unit(field), "") for field in fields]


def write_dictionary(handle, rows: list[tuple[str, ...]]) -> None:
    """One line per column of every file in the download."""
    writer = csv.writer(handle)
    writer.writerow(["file", "variable", "label", "unit", "vietcap_code"])
    writer.writerows(("*", name, label, "", "") for name, label in variable_labels(CSV_METADATA_HEADERS).items())
    writer.writerows(rows)


README_VI = """# Dữ liệu tài chính

- Mỗi dòng là một mã trong một kỳ, mỗi chỉ tiêu là một cột. Ghép các tệp theo `symbol`, `period`, `year`, `quarter`.
- `period` là `year` (cả năm) hoặc `quarter` (một quý). Dòng cả năm để trống `quarter`.
- `variables.csv` ghi tên đầy đủ, đơn vị và mã cũ của từng cột. Cột trong thuyết minh (`note.csv`) giữ nguyên mã.
- Tiền tính bằng đồng. Chi phí mang dấu âm. Cột có đuôi `_pct` tính bằng %: 15 nghĩa là 15%.
- Ô trống là chưa có dữ liệu. Số 0 trong báo cáo thường là khoản mục doanh nghiệp không có, như `revenue` của ngân hàng. Cột không có số nào trong phạm vi đã chọn được bỏ đi.
"""
README_EN = """# Financial data

- One row per symbol and period, one column per item. Join the files on `symbol`, `period`, `year`, `quarter`.
- `period` is `year` (full year) or `quarter` (a single quarter). Full-year rows leave `quarter` blank.
- `variables.csv` gives the full name, unit and former code of every column. Columns in the notes (`note.csv`) keep their codes.
- Money is in Vietnamese dong. Expenses are negative. Columns ending in `_pct` are in percent: 15 means 15%.
- A blank cell means no data. A 0 in a statement usually means the company has no such item, like `revenue` for a bank. Columns without any value in your selection are left out.
"""


def csv_readme(metric_tables: list[str]) -> str:
    text = localized(README_VI, README_EN)
    if "stock_metrics" in metric_tables:
        text += localized("- `stock_metrics.csv` là số mới nhất, mỗi mã một dòng, nên ghép theo `symbol`.\n",
                          "- `stock_metrics.csv` holds the latest values, one row per symbol, so join it on `symbol`.\n")
    if "stock_metrics_history" in metric_tables:
        text += f"- {localized(STOCK_METRICS_NOTE_VI, STOCK_METRICS_NOTE_EN)}\n"
    return f"{text}\n{line()}\n"


def write_financial_csv(connection: sqlite3.Connection, table: str, fields: list[str], labels: dict[str, str], period_clause: str, period_params: list[int | str], output: io.TextIOBase) -> int:
    """Write every financial dataset as one ticker-period observation per row."""
    writer = csv.writer(output)
    writer.writerow(CSV_METADATA_HEADERS + [column_name(field) for field in fields])
    count = 0
    for row in financial_records(connection, table, fields, period_clause, period_params):
        writer.writerow(row)
        count += 1
    return count




def financial_records(connection, table, fields, period_clause, period_params):
    """Rows with any value: symbol, year or quarter, year, quarter number, publication date, then the fields."""
    if not fields:
        return
    # Every other share is in percent, and the trailing margin is the only fraction in the statements.
    values = ", ".join(f"f.{quote_identifier(field)}" + (" * 100" if field == "rtq29" else "") for field in fields)
    sql = (
        "SELECT f.ticker, lower(f.period_kind), f.year_report, "
        "CASE WHEN f.period_kind != 'YEAR' THEN f.quarter_report END, "
        f"NULLIF(NULLIF(substr(f.public_date, 1, 10), '1970-01-01'), ''), {values} "
        f"FROM {table} f JOIN selected_financial_tickers t ON t.ticker = f.ticker WHERE {period_clause} "
        "ORDER BY f.ticker, f.year_report, f.quarter_report"
    )
    first = len(CSV_METADATA_HEADERS)
    for row in connection.execute(sql, list(period_params)):
        if any(not is_empty_financial_value(value) for value in row[first:]):
            yield tuple(row)




def write_financial_stata(target, connection, table, tickers, clause, params):
    from backend.services.stata_export import write_stata, write_statement

    if table in {"stock_metrics", "stock_metrics_history"}:
        fields, columns, rows = metric_table(table, tickers)
        labels = variable_labels(columns[:len(columns) - len(fields)])
        labels |= {name: label for name, label, _, _ in metric_variable_rows(fields)}
        write_stata(target, columns, rows, labels=labels)
    else:
        fields = export_fields(connection, table, clause, params)
        labels = {**database_financial_labels(connection, table), **financial_labels(table)}
        rows = financial_records(connection, table, fields, clause, params)
        # The codes find the shortened labels, as Stata allows 80 characters.
        titles = stata_labels([*CSV_METADATA_HEADERS, *fields], {**variable_labels(CSV_METADATA_HEADERS), **labels})
        write_statement(target, [*CSV_METADATA_HEADERS, *map(column_name, fields)], rows,
                        {column_name(field): title for field, title in titles.items()})





def append_financial_worksheet_rows(
    worksheet,
    connection: sqlite3.Connection,
    table: str,
    fields: list[str],
    period_clause: str,
    period_params: list[int | str],
) -> int:
    """Append a market dataset directly to a write-only worksheet.

    This avoids the former SQLite -> temporary CSV -> CSV parser -> OpenPyXL
    pipeline, which was especially expensive for whole-market exports.
    """
    from openpyxl.cell import WriteOnlyCell

    header_font, header_fill, _, header_alignment = generic_worksheet_styles(worksheet)
    banner(worksheet)
    header_cells = []
    for value in CSV_METADATA_HEADERS + [column_name(field) for field in fields]:
        cell = WriteOnlyCell(worksheet, value=value)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_alignment
        header_cells.append(cell)
    worksheet.append(header_cells)

    count = 0
    for row in financial_records(connection, table, fields, period_clause, period_params):
        # The workbook's default font is already Calibri 11.
        worksheet.append(row)
        count += 1
    return count




def style_single_ticker_worksheet(connection: sqlite3.Connection, worksheet, ticker: str, table: str, period_clause: str, period_params: list[int | str]) -> None:
    """Render one statement cell for cell like Vietcap's workbook, with our logo and contact lines in place of theirs."""
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    lines = workbook_rows(connection, ticker, table)
    available = {row[1] for row in connection.execute(f"PRAGMA table_info({table})")}
    data_fields = list(dict.fromkeys(field for field, _, _ in lines if field in available))
    quoted_fields = ", ".join(f'f.{quote_identifier(field)}' for field in data_fields)
    selected_fields = f", {quoted_fields}" if quoted_fields else ""
    rows = connection.execute(
        f"""
        SELECT f.year_report, f.quarter_report{selected_fields}
        FROM {table} f
        WHERE f.ticker = ? AND {period_clause}
        ORDER BY CASE f.period_kind WHEN 'YEAR' THEN 0 ELSE 1 END,
                 f.year_report, f.quarter_report
        """,
        [ticker, *period_params],
    ).fetchall()
    annual_rows = [row for row in rows if not row[1]]
    quarterly_rows = [row for row in rows if row[1]]

    dark_blue = "00308C"
    white = "FFFFFF"
    thin_blue = Side(style="thin", color=dark_blue)
    # Match the source Vietcap workbook rather than a compact web-export style.
    header_font = Font(name="Calibri", size=12, bold=True, color=white)
    metadata_label_font = Font(name="Calibri", size=12, bold=True, color=white)
    body_font = Font(name="Calibri", size=11)
    label_font = Font(name="Calibri", size=11, bold=True)
    child_label_font = Font(name="Calibri", size=11)
    header_fill = PatternFill("solid", fgColor=dark_blue)
    header_alignment = Alignment(horizontal="center", vertical="center")
    header_border = Border(left=thin_blue, right=thin_blue, top=thin_blue, bottom=thin_blue)

    banner(worksheet)
    worksheet.freeze_panes = None
    worksheet.sheet_properties.pageSetUpPr.fitToPage = True
    worksheet.page_setup.orientation = "landscape"
    worksheet.page_setup.fitToWidth = 1
    worksheet.page_setup.fitToHeight = 0
    worksheet.print_title_rows = "10:11"
    worksheet.column_dimensions["A"].width = 50.83203125
    for row_index, height in {10: 16, 11: 16}.items():
        worksheet.row_dimensions[row_index].height = height

    metadata = (
        (localized("Ngày xuất", "Export date"), datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).strftime("%d/%m/%Y")),
        (localized("Mã", "Ticker"), ticker),
        (localized("Thời gian", "Period"), localized("Năm, Quý", "Annual, quarterly") if annual_rows and quarterly_rows
         else localized("Năm", "Annual") if annual_rows else localized("Quý", "Quarterly")),
        (localized("Tiền tệ", "Currency"), "VND"),
    )
    for row_index, (label, value) in enumerate(metadata, start=4):
        label_cell = worksheet.cell(row_index, 1, label)
        value_cell = worksheet.cell(row_index, 2, value)
        label_cell.font, label_cell.fill, label_cell.border = metadata_label_font, header_fill, header_border
        label_cell.alignment = Alignment(horizontal="left", vertical="center")
        value_cell.font, value_cell.border = Font(name="Calibri", size=12), header_border
        worksheet.row_dimensions[row_index].height = 16

    annual_start = 2
    annual_end = annual_start + len(annual_rows) - 1
    quarterly_start = annual_end + 2 if annual_rows and quarterly_rows else (2 if quarterly_rows else None)
    quarterly_end = quarterly_start + len(quarterly_rows) - 1 if quarterly_start else None
    last_column = quarterly_end or annual_end or 2

    if annual_rows:
        worksheet.merge_cells(start_row=10, start_column=annual_start, end_row=10, end_column=annual_end)
        cell = worksheet.cell(10, annual_start, localized("Năm", "Annual"))
        cell.font, cell.fill, cell.alignment, cell.border = header_font, header_fill, header_alignment, header_border
    if quarterly_rows:
        worksheet.merge_cells(start_row=10, start_column=quarterly_start, end_row=10, end_column=quarterly_end)
        cell = worksheet.cell(10, quarterly_start, localized("Quý", "Quarterly"))
        cell.font, cell.fill, cell.alignment, cell.border = header_font, header_fill, header_alignment, header_border
    for column in range(2, last_column + 1):
        letter = get_column_letter(column)
        worksheet.column_dimensions[letter].width = 17.5
        if annual_rows and quarterly_rows and column == quarterly_start - 1:
            worksheet.column_dimensions[letter].width = 14.33
            continue
        period = annual_rows[column - annual_start] if annual_rows and annual_start <= column <= annual_end else quarterly_rows[column - quarterly_start] if quarterly_rows and quarterly_start <= column <= quarterly_end else None
        if period:
            value = period[0] if not period[1] else f"Q{period[1]} {period[0]}"
            cell = worksheet.cell(11, column, value)
            cell.font, cell.fill, cell.alignment, cell.border = header_font, header_fill, header_alignment, header_border
    for row_index in (10, 11):
        cell = worksheet.cell(row_index, 1)
        cell.font, cell.fill, cell.alignment, cell.border = header_font, header_fill, header_alignment, header_border

    # Setting a style is the slowest part of a sheet, so equal cells share the first one's.
    styles: dict[str, object] = {}
    field_value_index = {field: index + 2 for index, field in enumerate(data_fields)}
    for row_index, (field, label, indent) in enumerate(lines, start=12):
        label_cell = worksheet.cell(row_index, 1, label)
        label_cell.font = child_label_font if indent else label_font
        label_cell.alignment = Alignment(horizontal="left", vertical=None if indent else "center", indent=indent)
        periods: list[tuple[int, sqlite3.Row | tuple]] = []
        periods.extend((annual_start + index, row) for index, row in enumerate(annual_rows))
        if quarterly_start is not None:
            periods.extend((quarterly_start + index, row) for index, row in enumerate(quarterly_rows))
        for column, period in periods:
            value_index = field_value_index.get(field)
            value = period[value_index] if value_index is not None else None
            # Vietcap's workbooks start in 2018 and show 0, not a blank, for unreported items.
            if value is None and field and period[0] >= 2018:
                value = 0
            if value is None:
                continue
            cell = worksheet.cell(row_index, column, value)
            kind = "number" if isinstance(value, (int, float)) else "text"
            if kind in styles:
                cell._style = styles[kind]
                continue
            cell.font = body_font
            if kind == "number":
                cell.number_format = "#,##0"
            styles[kind] = cell._style




def generic_worksheet_styles(worksheet):
    """Apply a compact, readable baseline to multi-company data sheets."""
    from openpyxl.styles import Alignment, Font, PatternFill

    header_fill = PatternFill("solid", fgColor="00308C")
    header_font = Font(name="Calibri", size=12, bold=True, color="FFFFFF")
    body_font = Font(name="Calibri", size=11)
    return header_font, header_fill, body_font, Alignment(horizontal="center", vertical="center", wrap_text=True)
