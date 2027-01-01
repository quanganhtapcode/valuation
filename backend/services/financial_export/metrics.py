"""Stock metrics (latest and history) as worksheets or CSV."""

import logging
from backend.services.export_labels import localized, variable_labels
from backend.services.mark import banner
from flask import request
import os
import csv
import sqlite3
from datetime import datetime
from backend.db import db_file
from backend.market_standard import FRACTIONS, metric_name
from backend.services.financial_export.fields import (
    BANK_ONLY_METRICS,
    STOCK_METRIC_COLUMNS,
    bank_metric_expression,
    quote_identifier,
    selected_bank_tickers,
)

logger = logging.getLogger(__name__)


STOCK_METRICS_NOTE_VI = (
    "P/E và P/B lịch sử có hai cột mỗi chỉ số vì hai cách xác định giá có thể khác nhau. "
    "Độ phủ tùy mã và chỉ số; dữ liệu sớm nhất hiện có là 2006, chưa bảo đảm đầy đủ từ IPO."
)


STOCK_METRICS_NOTE_EN = (
    "Historical P/E and P/B have two columns each because the price conventions may differ. "
    "Coverage varies by ticker and metric; available history starts in 2006 "
    "and is not guaranteed to cover every ticker from IPO."
)




def history_identifier_fields() -> list[str]:
    fields = ["ticker", "year_report"]
    if (request.args.get("period_kind") or "year").strip().lower() != "year":
        fields.append("quarter_report")
    return fields




def stats_financial_rows(tickers: list[str]) -> tuple[list[str], list[sqlite3.Row]]:
    """Read the latest stock metrics collected by vci_stats_financial.py."""
    db_path = db_file("stats_financial")
    if not db_path or not os.path.exists(db_path):
        return [], []
    try:
        with sqlite3.connect(f"file:{db_path}?mode=ro", uri=True) as connection:
            connection.row_factory = sqlite3.Row
            available = {row[1] for row in connection.execute("PRAGMA table_info(stats_financial)")}
            banks = selected_bank_tickers(tickers)
            fields = [field for field, _, _ in STOCK_METRIC_COLUMNS
                      if field in available and (field not in BANK_ONLY_METRICS or banks)]
            expressions = [bank_metric_expression(field, quote_identifier(field), banks, "ticker") for field in fields]
            if not fields:
                return [], []
            placeholders = ",".join("?" for _ in tickers)
            rows = connection.execute(
                f"SELECT ticker, {', '.join(expressions)} "
                f"FROM stats_financial WHERE UPPER(ticker) IN ({placeholders}) ORDER BY ticker",
                [ticker.upper() for ticker in tickers],
            ).fetchall()
        return fields, rows
    except sqlite3.Error as exc:
        logger.warning("Could not include stock metrics in export: %s", exc)
        return [], []




def write_stock_metrics_worksheet(worksheet, tickers: list[str], single_ticker: bool) -> None:
    """Write current valuation and financial ratios into a dedicated export sheet."""
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

    fields, rows = stats_financial_rows(tickers)
    names = variable_labels(fields)
    labels = {field: (names[field], kind) for field, _, kind in STOCK_METRIC_COLUMNS if field in names}
    dark_blue, white = "00308C", "FFFFFF"
    side = Side(style="thin", color=dark_blue)
    border = Border(left=side, right=side, top=side, bottom=side)
    header_fill = PatternFill("solid", fgColor=dark_blue)
    header_font = Font(name="Calibri", size=12, bold=True, color=white)
    body_font = Font(name="Calibri", size=11)

    if single_ticker:
        banner(worksheet)
        ticker = tickers[0]
        metadata = (
            (localized("Ngày xuất", "Export date"), datetime.utcnow().strftime("%d/%m/%Y")),
            (localized("Mã cổ phiếu", "Ticker"), ticker),
            (localized("Kỳ", "Period"), localized("TTM / mới nhất", "TTM / latest")),
            (localized("Đơn vị", "Unit"), "VND"),
        )
        for row_index, (label, value) in enumerate(metadata, start=4):
            label_cell, value_cell = worksheet.cell(row_index, 1, label), worksheet.cell(row_index, 2, value)
            label_cell.font, label_cell.fill, label_cell.border = header_font, header_fill, border
            value_cell.font, value_cell.border = body_font, border
        worksheet.column_dimensions["A"].width = 34
        worksheet.column_dimensions["B"].width = 24
        value_by_field = dict(rows[0]) if rows else {}
        for row_index, field in enumerate(fields, start=10):
            label, kind = labels[field]
            label_cell, value_cell = worksheet.cell(row_index, 1, label), worksheet.cell(row_index, 2, value_by_field.get(field))
            label_cell.font = Font(name="Calibri", size=11, bold=True)
            value_cell.font = body_font
            value_cell.alignment = Alignment(horizontal="right")
            if kind == "percent":
                value_cell.number_format = "0.00%"
            elif kind == "number":
                value_cell.number_format = "#,##0"
            elif kind == "multiple":
                value_cell.number_format = "0.00x"
        worksheet.freeze_panes = "A10"
        return

    worksheet.freeze_panes = "B5"
    append_stock_metric_rows(worksheet, fields, rows, ["ticker"], labels)




def stats_financial_history_rows(tickers: list[str]) -> tuple[list[str], list[sqlite3.Row]]:
    """Read quarterly and annual metric history selected by the export period."""
    db_path = db_file("stats_financial")
    if not db_path or not os.path.exists(db_path):
        return [], []
    kind = (request.args.get("period_kind") or "year").strip().lower()
    try:
        from_year = int(request.args.get("from_year") or 2020)
        to_year = int(request.args.get("to_year") or datetime.utcnow().year)
        from_quarter = int(request.args.get("from_quarter") or 1)
        to_quarter = int(request.args.get("to_quarter") or 4)
    except ValueError:
        return [], []
    try:
        with sqlite3.connect(f"file:{db_path}?mode=ro", uri=True) as connection:
            connection.row_factory = sqlite3.Row
            available = {row[1] for row in connection.execute("PRAGMA table_info(stats_financial_history)")}
            fields = [field for field, _, _ in STOCK_METRIC_COLUMNS
                      if (field in available and field not in ("pe", "pb"))
                      or field in ("pe_ssi", "pe_vietcap", "pb_ssi", "pb_vietcap")]
            if kind == "year":
                fields = [field for field in fields if field != "period_date"]
            banks = selected_bank_tickers(tickers)
            fields = [field for field in fields if field not in BANK_ONLY_METRICS or banks]
            tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            has_ssi = "ssi_stats_financial_history" in tables
            has_provenance = "stock_metrics_provenance" in tables
            if has_ssi and not has_provenance:
                raise sqlite3.OperationalError("SSI history exists without source provenance")
            join = (
                "LEFT JOIN ssi_stats_financial_history s USING(ticker,year_report,quarter_report)"
                if has_ssi else ""
            )
            expressions = []
            for field in fields:
                if field in ("pe_ssi", "pb_ssi"):
                    metric = field.split("_")[0]
                    expressions.append(f"{'s.' + metric if has_ssi else 'NULL'} AS {field}")
                elif field in ("pe_vietcap", "pb_vietcap"):
                    metric = field.split("_")[0]
                    value = f"h.{metric}" if metric in available else "NULL"
                    if has_provenance:
                        value = f"""CASE WHEN EXISTS (
                            SELECT 1 FROM stock_metrics_provenance p
                            WHERE p.ticker=h.ticker AND p.year_report=h.year_report
                            AND p.quarter_report=h.quarter_report AND p.field='{metric}'
                            AND p.data_source='SSI') THEN NULL ELSE {value} END"""
                    expressions.append(f"{value} AS {field}")
                else:
                    expressions.append(bank_metric_expression(field, f"h.{quote_identifier(field)}", banks, "h.ticker"))
            if not fields:
                return [], []
            placeholders = ",".join("?" for _ in tickers)
            where = [f"UPPER(h.ticker) IN ({placeholders})", "h.year_report BETWEEN ? AND ?"]
            params: list[object] = [ticker.upper() for ticker in tickers] + [from_year, to_year]
            if kind == "year":
                where.append("h.quarter_report = 5")
            elif kind == "quarter":
                where.append("h.quarter_report BETWEEN 1 AND 4")
                where.append("(h.year_report * 4 + h.quarter_report) BETWEEN ? AND ?")
                params.extend([from_year * 4 + from_quarter, to_year * 4 + to_quarter])
            rows = connection.execute(
                f"SELECT h.ticker, h.year_report, h.quarter_report, {', '.join(expressions)} "
                f"FROM stats_financial_history h {join} WHERE {' AND '.join(where)} "
                "ORDER BY h.ticker, h.year_report, h.quarter_report",
                params,
            ).fetchall()
        return fields, rows
    except sqlite3.Error as exc:
        logger.warning("Could not include stock-metric history in export: %s", exc)
        return [], []




def append_stock_metric_rows(worksheet, fields, rows, identifiers, labels) -> None:
    """Append typed metric rows to normal and streaming Excel worksheets."""
    from openpyxl.cell import WriteOnlyCell
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    banner(worksheet)
    identifier_labels = variable_labels(identifiers)
    header = [identifier_labels[field] for field in identifiers] + [labels[field][0] for field in fields]
    side = Side(style="thin", color="00308C")
    cells = []
    for column, value in enumerate(header, start=1):
        worksheet.column_dimensions[get_column_letter(column)].width = 18
        cell = WriteOnlyCell(worksheet, value=value)
        cell.font = Font(name="Calibri", size=12, bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="00308C")
        cell.border = Border(left=side, right=side, top=side, bottom=side)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cells.append(cell)
    worksheet.append(cells)
    formats = {"percent": "0.00%", "number": "#,##0", "multiple": "0.00x"}
    for row in rows:
        cells = []
        for field in [*identifiers, *fields]:
            cell = WriteOnlyCell(worksheet, value=row[field])
            cell.font = Font(name="Calibri", size=11)
            if field in labels:
                cell.number_format = formats.get(labels[field][1], "General")
            cells.append(cell)
        worksheet.append(cells)




def write_stock_metrics_history_worksheet(worksheet, tickers: list[str]) -> None:
    fields, rows = stats_financial_history_rows(tickers)
    names = variable_labels(fields)
    labels = {field: (names[field], kind) for field, _, kind in STOCK_METRIC_COLUMNS if field in names}
    identifiers = history_identifier_fields()
    worksheet.freeze_panes = "C5" if len(identifiers) == 2 else "D5"
    append_stock_metric_rows(worksheet, fields, rows, identifiers, labels)




# A price multiple or capital ratio of exactly 0 is how the source writes a missing one.
ZERO_IS_MISSING = {"pe", "pb", "pe_ssi", "pe_vietcap", "pb_ssi", "pb_vietcap", "ps", "price_to_cash_flow",
                   "ev_to_ebitda", "car", "ldr", "casa_ratio"}


def metric_value(field: str, value, bank: bool = False):
    """As in the market files: percentages in points, costs to income as a positive share.

    Banks have no inventories, current assets and so on, which the source also writes as 0.
    """
    if not isinstance(value, (int, float)) or (
            value == 0 and (field in ZERO_IS_MISSING or (bank and field != "dividend_yield"))):
        return None
    if field == "cir":
        return round(abs(value) * 100, 6)
    return round(value * 100, 6) if field in FRACTIONS else value


def metric_unit(field: str) -> str:
    if metric_name(field).endswith("_pct"):
        return "%"
    kind = {name: kind for name, _, kind in STOCK_METRIC_COLUMNS}[field]
    return {"market_cap": "VND", "shares": "shares"}.get(field, {"multiple": "x", "number": "days"}.get(kind, ""))


def metric_table(table: str, tickers: list[str]) -> tuple[list[str], list[str], list[tuple]]:
    """(source fields, column names, rows) for analysis; ``period_date`` repeats the year and quarter."""
    history = table == "stock_metrics_history"
    fields, rows = (stats_financial_history_rows if history else stats_financial_rows)(tickers)
    fields = [field for field in fields if field != "period_date"]
    banks = selected_bank_tickers(tickers)
    identifiers = ["symbol", "period", "year", "quarter"] if history else ["symbol"]

    def period(row) -> tuple:
        quarter = row["quarter_report"]
        return ("year", row["year_report"], None) if quarter == 5 else ("quarter", row["year_report"], quarter)

    return fields, identifiers + [metric_name(field) for field in fields], [
        (row["ticker"], *(period(row) if history else ()), *(metric_value(field, row[field], row["ticker"].upper() in banks) for field in fields))
        for row in rows
    ]


def write_metrics_csv(handle, table: str, tickers: list[str]) -> list[str]:
    fields, columns, rows = metric_table(table, tickers)
    writer = csv.writer(handle)
    writer.writerow(columns)
    writer.writerows(rows)
    return fields
