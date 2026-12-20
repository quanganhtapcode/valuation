"""Stock metrics (latest and history) as worksheets or CSV."""

import logging
from backend.services.export_labels import localized, variable_labels
from flask import request
import os
import csv
import sqlite3
from datetime import datetime
from backend.db import db_file
from backend.services.financial_export.fields import (
    BANK_ONLY_METRICS,
    STOCK_METRIC_COLUMNS,
    bank_metric_expression,
    quote_identifier,
    selected_bank_tickers,
)

logger = logging.getLogger(__name__)


STOCK_METRICS_SOURCE_NOTE_VI = (
    "Nguồn chỉ số cổ phiếu: Vietcap; lịch sử được bổ sung từ SSI tại các kỳ hoặc ô còn thiếu "
    "sau khi đối chiếu chỉ số theo cùng mã và kỳ báo cáo. Ưu tiên giá trị Vietcap khi có. "
    "PE/PB lịch sử được xuất riêng thành pe_ssi, pe_vietcap, pb_ssi, pb_vietcap; cách xác định giá giữa hai nguồn có thể khác nhau. "
    "Độ phủ tùy mã và chỉ số; dữ liệu sớm nhất hiện có là 2006, chưa bảo đảm đầy đủ từ IPO."
)


STOCK_METRICS_SOURCE_NOTE_EN = (
    "Stock metric source: Vietcap, with SSI backfilling missing historical periods or values "
    "after matching metrics for the same ticker and reporting period. Existing Vietcap values "
    "take priority. Historical PE/PB are exported separately as pe_ssi, pe_vietcap, pb_ssi, pb_vietcap; source valuation price conventions may differ. "
    "Coverage varies by ticker and metric; available history starts in 2006 "
    "and is not guaranteed to cover every ticker from IPO."
)




def append_metric_source_note(worksheet) -> None:
    """Place source attribution below Excel metric data without a separate sheet."""
    from openpyxl.cell import WriteOnlyCell
    from openpyxl.styles import Alignment, Font

    worksheet.append([])
    cell = WriteOnlyCell(worksheet, value=localized("Nguồn P/E và P/B gồm SSI và Vietcap.", "P/E and P/B sources include SSI and Vietcap."))
    cell.font = Font(name="Calibri", size=10, italic=True, color="666666")
    cell.alignment = Alignment(vertical="top")
    worksheet.append([cell])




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
        ticker = tickers[0]
        metadata = (
            (localized("Ngày xuất", "Export date"), datetime.utcnow().strftime("%d/%m/%Y")),
            (localized("Mã cổ phiếu", "Ticker"), ticker),
            (localized("Kỳ", "Period"), localized("TTM / mới nhất", "TTM / latest")),
            (localized("Đơn vị", "Unit"), "VND"),
        )
        for row_index, (label, value) in enumerate(metadata, start=1):
            label_cell, value_cell = worksheet.cell(row_index, 1, label), worksheet.cell(row_index, 2, value)
            label_cell.font, label_cell.fill, label_cell.border = header_font, header_fill, border
            value_cell.font, value_cell.border = body_font, border
        worksheet.column_dimensions["A"].width = 34
        worksheet.column_dimensions["B"].width = 24
        value_by_field = dict(rows[0]) if rows else {}
        for row_index, field in enumerate(fields, start=7):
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
        worksheet.freeze_panes = "A7"
        return

    worksheet.freeze_panes = "B2"
    append_stock_metric_rows(worksheet, fields, rows, ["ticker"], labels)




def write_stock_metrics_csv(handle, tickers: list[str]) -> int:
    fields, rows = stats_financial_rows(tickers)
    writer = csv.writer(handle)
    writer.writerow(["ticker"] + fields)
    for row in rows:
        writer.writerow([row["ticker"]] + [row[field] for field in fields])
    return len(rows)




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
    worksheet.freeze_panes = "C2" if len(identifiers) == 2 else "D2"
    append_stock_metric_rows(worksheet, fields, rows, identifiers, labels)




def write_stock_metrics_history_csv(handle, tickers: list[str]) -> int:
    fields, rows = stats_financial_history_rows(tickers)
    writer = csv.writer(handle)
    identifiers = history_identifier_fields()
    writer.writerow(identifiers + fields)
    for row in rows:
        writer.writerow([row[field] for field in identifiers + fields])
    return len(rows)
