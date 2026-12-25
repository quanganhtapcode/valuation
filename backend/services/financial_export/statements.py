"""Financial statements written as CSV, Stata or styled worksheets."""

from backend.services.export_labels import localized, variable_labels
import io
import csv
import sqlite3
from datetime import datetime
from zoneinfo import ZoneInfo
from backend.services.financial_export.fields import (
    CSV_METADATA_HEADERS,
    STOCK_METRIC_COLUMNS,
    database_financial_labels,
    export_fields,
    financial_labels,
    is_empty_financial_value,
    quote_identifier,
    workbook_rows,
)
from backend.services.financial_export.metrics import (
    STOCK_METRICS_SOURCE_NOTE_EN,
    STOCK_METRICS_SOURCE_NOTE_VI,
    history_identifier_fields,
    stats_financial_history_rows,
    stats_financial_rows,
)




def csv_variable_names(fields: list[str]) -> list[str]:
    """Return source-stable Vietcap codes for every statement variable.

    CSV is intended for programmatic analysis, so it must not mix readable
    aliases (such as ``rev``) with source codes (such as ``isb27``).
    """
    used: set[str] = set()
    names: list[str] = []
    for field in fields:
        base = field.lower()
        name = base
        suffix = 2
        while name in used:
            name = f"{base}_{suffix}"
            suffix += 1
        names.append(name)
        used.add(name)
    return names




def csv_readme_section(table: str, fields: list[str], labels: dict[str, str]) -> str:
    """Describe a CSV file and map its source-stable headers to labels."""
    variable_names = csv_variable_names(fields)
    lines = [
        f"## {table}.csv",
        "",
        "All financial data columns use the original Vietcap field code exactly. "
        "The table below maps each code to its display label.",
        "",
        "| Vietcap field code / CSV column | Display label |",
        "| --- | --- |",
    ]
    for variable_name, field in zip(variable_names, fields):
        original = labels.get(field.lower(), field).replace("|", "\\|")
        lines.append(f"| `{variable_name}` | {original} |")
    lines.extend(["", "Shared identifier columns: `ticker`, `period_kind`, `year`, `quarter`, `period_months`, `public_date`.", ""])
    return "\n".join(lines)




def csv_readme(metric_tables: list[str], statement_sections: list[str]) -> str:
    lines = [
        "# Financial data export", "",
        "All statement CSV files use wide format: one row represents one ticker and reporting period; each financial item is a separate column.",
        "Statement-variable columns are the original Vietcap codes (`isa*`, `isb*`, `bsa*`, `cfa*`, `cfb*`). Their human-readable labels are listed under each CSV section below.",
        "Values are reported in VND unless otherwise noted. The rtq29 net profit margin, when present, is a decimal ratio. Blank values mean the source did not provide a value for that period.",
        "For annual rows, `quarter` is empty. Annual-only Stock Metrics History exports omit `quarter_report` and `period_date`; in mixed history, annual observations use `quarter_report = 5`.",
        "",
        "## Stock metrics", "",
        STOCK_METRICS_SOURCE_NOTE_VI, "",
        STOCK_METRICS_SOURCE_NOTE_EN, "",
        "`Stock Metrics.csv` contains the latest available snapshot. `Stock Metrics History.csv` contains the selected annual and/or quarterly history.",
        "Multiples such as `pe` and `pb` are expressed in x. Rate fields such as `roe`, `roa`, margins, NIM, CIR, CAR, CASA, NPL and LDR are decimal ratios (for example `0.15` means 15%).",
        "",
    ]
    metric_labels = variable_labels(field for field, _, _ in STOCK_METRIC_COLUMNS)
    identifiers = variable_labels([*CSV_METADATA_HEADERS, "year_report", "quarter_report"])
    lines.extend(["## " + localized("Cột định danh", "Identifiers"), "",
                  "| Field | Label |", "| --- | --- |"])
    lines.extend(f"| `{key}` | {value} |" for key, value in identifiers.items())
    lines.append("")
    if "stock_metrics" in metric_tables:
        lines.extend(["### Stock Metrics.csv", "", "Current snapshot fields include `ticker` and the following fields when available:", "", "| CSV column | Original name |", "| --- | --- |"])
        lines.extend(f"| `{field}` | {label} |" for field, label in metric_labels.items() if field not in ("pe_ssi", "pe_vietcap", "pb_ssi", "pb_vietcap"))
        lines.append("")
    if "stock_metrics_history" in metric_tables:
        lines.extend(["### Stock Metrics History.csv", "", "Historical fields include `ticker`, `year_report`, and metric columns. Quarterly/mixed exports also include `quarter_report` and `period_date`:", "", "| CSV column | Original name |", "| --- | --- |"])
        lines.extend(f"| `{field}` | {label} |" for field, label in metric_labels.items() if field not in ("pe", "pb") and (field != "period_date" or len(history_identifier_fields()) == 3))
        lines.append("")
    return "\n".join(lines + statement_sections)




def write_financial_csv(connection: sqlite3.Connection, table: str, fields: list[str], labels: dict[str, str], period_clause: str, period_params: list[int | str], output: io.TextIOBase) -> int:
    """Write every financial dataset as one ticker-period observation per row."""
    writer = csv.writer(output)
    writer.writerow(CSV_METADATA_HEADERS + csv_variable_names(fields))
    count = 0
    for row in financial_records(connection, table, fields, period_clause, period_params):
        writer.writerow(row)
        count += 1
    return count




def financial_records(connection, table, fields, period_clause, period_params):
    if not fields:
        return
    params = list(period_params)
    sql = (
        f"SELECT f.ticker, f.period_kind, f.year_report, f.quarter_report, f.length_report, "
        f"COALESCE(f.public_date, ''), {', '.join(f'f.{quote_identifier(field)}' for field in fields)} "
        f"FROM {table} f JOIN selected_financial_tickers t ON t.ticker = f.ticker WHERE {period_clause} "
        "ORDER BY f.ticker, f.year_report, f.quarter_report"
    )
    for row in connection.execute(sql, params):
        if any(not is_empty_financial_value(value) for value in row[6:]):
            yield tuple(row)




def write_financial_stata(target, connection, table, tickers, clause, params):
    from backend.services.stata_export import write_stata, write_statement

    if table in {"stock_metrics", "stock_metrics_history"}:
        history = table == "stock_metrics_history"
        fields, rows = (stats_financial_history_rows if history else stats_financial_rows)(tickers)
        columns = (history_identifier_fields() if history else ["ticker"]) + fields
        write_stata(target, columns, (tuple(row[k] for k in columns) for row in rows),
                    labels=variable_labels([*columns, "period_kind"]))
    else:
        fields = export_fields(connection, table, clause, params)
        labels = {**database_financial_labels(connection, table), **financial_labels(table)}
        # Vietcap length_report is a period code (5 = year), not a count of months.
        columns = [field for field in CSV_METADATA_HEADERS if field != "period_months"]
        rows = financial_records(connection, table, fields, clause, params)
        write_statement(target, columns + csv_variable_names(fields), rows, {**variable_labels(columns), **labels})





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
    header_cells = []
    for value in CSV_METADATA_HEADERS + csv_variable_names(fields):
        cell = WriteOnlyCell(worksheet, value=value)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_alignment
        header_cells.append(cell)
    worksheet.append(header_cells)

    sql = (
        f"SELECT f.ticker, f.period_kind, f.year_report, f.quarter_report, f.length_report, "
        f"COALESCE(f.public_date, ''), {', '.join(f'f.{quote_identifier(field)}' for field in fields)} "
        f"FROM {table} f JOIN selected_financial_tickers t ON t.ticker = f.ticker WHERE {period_clause} "
        "ORDER BY f.ticker, f.year_report, f.quarter_report"
    )
    count = 0
    for row in connection.execute(sql, period_params):
        values = row[6:]
        if not any(not is_empty_financial_value(value) for value in values):
            continue
        # The workbook's default font is already Calibri 11.
        worksheet.append(row)
        count += 1
    return count




def style_single_ticker_worksheet(connection: sqlite3.Connection, worksheet, ticker: str, table: str, period_clause: str, period_params: list[int | str]) -> None:
    """Render one statement cell for cell like Vietcap's workbook, without its logo and contact lines."""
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

    worksheet.freeze_panes = None
    worksheet.sheet_properties.pageSetUpPr.fitToPage = True
    worksheet.page_setup.orientation = "landscape"
    worksheet.page_setup.fitToWidth = 1
    worksheet.page_setup.fitToHeight = 0
    worksheet.print_title_rows = "10:11"
    worksheet.column_dimensions["A"].width = 50.83203125
    for row_index, height in {1: 17.5, 2: 17.5, 3: 40, 10: 16, 11: 16}.items():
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
