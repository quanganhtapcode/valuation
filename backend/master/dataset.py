"""The datasets of the Downloads page as files of any length, for the /master page.

Same names, units and layouts as the public files, without their limits on rows, symbols and years.
Runs inside ``backend.master.worker``.
"""

from __future__ import annotations

import csv
import inspect
import io
import multiprocessing
import sqlite3
import zipfile
from pathlib import Path
from urllib.parse import urlencode

from flask import Flask, request

from backend.db import db_file, read_connection
from backend.master.xlsx import Book
from backend.routes import downloads, market_exports
from backend.services import export_jobs, market_workbook
from backend.services.export_labels import localized, variable_labels
from backend.services.financial_export import fields as statement_fields
from backend.services.financial_export import metrics, statements
from backend.services.macro_series import SERIES as MACRO_SERIES
from backend.services.macro_workbook import write_macro_workbook
from backend.services.stata_export import write_long
from backend.services.workbook_style import today

ZIP_ABOVE = 50_000_000  # bytes; prices of every stock are 300 MB as plain CSV
STATEMENTS = ("income_statement", "balance_sheet", "cash_flow", "note")
EXCEL_COLUMNS = 16_384
WORKBOOKS_AT_ONCE = 3  # the other half of the processors is for the website


class NoData(Exception):
    """Nothing matches the choices."""


def build(job, kind: str, params: dict[str, str]) -> dict:
    """Write ``job.folder / 'file'`` and describe it; ``job.step(rows=…)`` reports progress."""
    scratch = job.folder / "tmp"
    scratch.mkdir(exist_ok=True)
    with Flask(__name__).test_request_context(f"/?{urlencode(params)}"):
        return {"market": market, "financials": financials}[kind](job, job.folder / "file", scratch)


# ── market and macro data ───────────────────────────────────────────────────

def market(job, path: Path, _scratch: Path) -> dict:
    args = request.args
    name, form = args["dataset"], args["format"]
    dataset = market_exports.DATASETS[name]
    stem = market_exports.file_stem(name, dataset, args)
    macro = name == "macro-prices"
    wide = macro and args.get("shape") == "wide" and form != "xlsx"
    if macro and form == "xlsx":
        table, history = market_exports.macro_rows(dataset, args, unlimited=True)
        if not table:
            raise NoData
        write_macro_workbook(path, title=localized(dataset.vi, dataset.en), rows=table, history=history)
        return {"name": f"{stem}.xlsx", "rows": len(table)}

    chosen = {key: value for key, value in args.items() if not (wide and key == "columns")}
    sql, values = market_exports.export_query(dataset, chosen, unlimited=True)
    names = list(market_exports.export_columns(dataset, chosen))
    labels = {field: localized(*pair) for field, pair in market_exports.column_labels(dataset, names).items()}
    units = {symbol: series.unit[args.get("label_lang") != "vi"] for symbol, series in MACRO_SERIES.items()}
    unit = names.index("unit") if macro and "unit" in names else None

    with read_connection(dataset.path()) as connection:
        connection.row_factory = None
        # Sorting millions of rows is one long call, which only SQLite itself can interrupt.
        connection.set_progress_handler(job.check, 20_000)

        def read():
            for row in connection.execute(sql, values):
                yield row if unit is None else (*row[:unit], units.get(row[unit], ""), *row[unit + 1:])

        if wide:
            names, table, labels = market_exports.wide_table([row[:3] for row in read()])
            rows = lambda: iter(table)  # noqa: E731
        else:
            rows = read

        count = 0

        def counted():
            nonlocal count
            count = 0
            for row in rows():
                yield row
                count += 1
                if count % 5000 == 0:
                    job.step(rows=count)

        extra = {}
        if form == "dta":
            write_long(path, names, counted, labels=labels)
        elif form == "xlsx":
            extra = market_book(path, name, dataset, names, labels, counted())
        else:
            with path.open("w", encoding="utf-8-sig", newline="") as output:
                writer = csv.writer(output)
                writer.writerow([f"{labels[field]} [{field}]" for field in names] if "label_lang" in args else names)
                safe = market_exports.safe_cell
                writer.writerows([round(value, 6) if isinstance(value, float) else safe(value) for value in row] for row in counted())
    if not count:
        raise NoData
    if path.stat().st_size > ZIP_ABOVE and form != "xlsx":
        packed = path.with_name("packed")
        with zipfile.ZipFile(packed, "w", zipfile.ZIP_DEFLATED, compresslevel=1) as archive:
            archive.write(path, f"{stem}.{form}")
        packed.replace(path)
        form = f"{form}.zip"
    return {"name": f"{stem}.{form}", "rows": count, **extra}


def market_book(path: Path, name: str, dataset, names: list[str], labels: dict[str, str], rows) -> dict:
    """Like ``market_workbook.write_market_workbook``, written row by row and over several sheets."""
    series = market_exports.series_names(name, dataset) if "symbol" in names else None
    fields, labels, at = list(names), dict(labels), 0
    if series:
        at = fields.index("symbol") + 1
        fields.insert(at, "series")
        labels["series"] = localized("Tên", "Name")
    if "date" in labels:
        labels["date"] = localized("Ngày", "Date")
    headers = [labels[field] + market_workbook.unit_suffix(field) for field in fields]
    texts = {place: {code: localized(*pair) for code, pair in market_workbook.VALUES[field].items()}
             for place, field in enumerate(fields) if field in market_workbook.VALUES}
    dates = [args for args in (request.args.get("from"), request.args.get("to")) if args]
    book = Book(
        path, headers, name=localized("Dữ liệu", "Data"),
        formats=["dd/mm/yyyy" if field in market_workbook.DATES else market_workbook.number_format(field) for field in fields],
        widths=[market_workbook.column_width(field, header) for field, header in zip(fields, headers)],
        info=[(localized("Ngày xuất", "Export date"), today()),
              (localized("Dữ liệu", "Dataset"), localized(dataset.vi, dataset.en)),
              (localized("Thời gian", "Period"), " – ".join(dates) or localized("Tất cả", "All")),
              (localized("Ghi chú", "Note"), localized(dataset.note_vi, dataset.note_en))])
    for row in rows:
        if series:
            row = (*row[:at], series.get(row[at - 1], ("",))[0], *row[at:])
        if texts:
            row = [texts[place].get(value, value) if place in texts else value for place, value in enumerate(row)]
        book.add(row)
    sheets = book.sheets
    book.table([localized("Cột", "Column"), localized("Mã cột trong CSV và Stata", "Code in CSV and Stata")],
               name=localized("Mô tả cột", "Columns"), widths=[60, 32])
    for field, header in zip(fields, headers):
        book.add((header, "" if field == "series" else field))
    book.close()
    return {"sheets": sheets, "cut": book.cut}


# ── financial statements and ratios ─────────────────────────────────────────

def every_ticker() -> list[str]:
    """The catalog and the companies that left the market but still have statements."""
    with read_connection(db_file("financials")) as connection:
        known = {row[0] for table in STATEMENTS for row in connection.execute(f"SELECT DISTINCT ticker FROM {table}")}
    with_catalog = known | set(catalog_tickers())
    return sorted(ticker for ticker in with_catalog if ticker)


catalog_tickers = downloads._selected_market_tickers


def financials(job, path: Path, scratch: Path) -> dict:
    args = request.args
    tickers = every_ticker() if args.get("scope") == "market" and not args.get("exchanges") else catalog_tickers()
    if not tickers:
        raise NoData
    if args["format"] == "xlsx" and len(tickers) > 1 and args.get("delivery") != "zip":
        result = statement_book(job, path, tickers)
    else:
        # This process makes one file and ends, so the public limits can be lifted here.
        downloads.MAX_EXCEL_TICKERS = len(tickers)
        downloads.EXPORT_TEMP_DIR = scratch
        downloads._selected_market_tickers = lambda: tickers
        downloads._write_company_workbooks = company_workbooks
        export_jobs.report = lambda done, total: job.step(done=done, total=total)
        response = inspect.unwrap(downloads.financial_bulk_export)()
        if isinstance(response, tuple):
            error = response[0].get_json().get("error", "")
            raise NoData if response[1] == 400 else RuntimeError(error)
        response.direct_passthrough = False
        with path.open("wb") as output:
            for chunk in response.iter_encoded():
                output.write(chunk)
        name = response.headers["Content-Disposition"].split("filename=")[-1].split(";")[0].strip('"')
        response.close()
        result = {"ending": Path(name).suffix}
    ending = result.pop("ending", ".xlsx")
    subject = ("-".join(tickers) if len(tickers) <= 5 else f"{len(tickers)}-tickers")
    form = {"xlsx": "excel", "dta": "stata"}.get(args["format"], "csv")
    return {"name": f"financials-{subject}-{form}_{args['from_year']}-{args['to_year']}{ending}", **result}


_choices: tuple = ()


def _prepare(*choices) -> None:
    global _choices
    # A connection must not be shared between processes.
    _choices = (sqlite3.connect(f"{Path(db_file('financials')).resolve().as_uri()}?mode=ro", uri=True), *choices)


def _company(ticker: str) -> tuple[str, bytes]:
    connection, tables, clause, values = _choices
    output = io.BytesIO()
    downloads._company_workbook(connection, ticker, tables, clause, values).save(output)
    return ticker, output.getvalue()


def company_workbooks(path, connection, tickers, tables, clause, values) -> None:
    """The public function of ``downloads`` takes a quarter of an hour for the whole market, so several processes share it."""
    with_statements = [table for _, table, _ in tables if not table.startswith("stock_metrics")]
    if with_statements:
        found = {row[0] for table in with_statements for row in connection.execute(
            f"SELECT DISTINCT f.ticker FROM {table} f WHERE {clause}", values)}
        tickers = [ticker for ticker in tickers if ticker in found]
    if not tickers:
        raise ValueError("No data matches the selected scope")
    # Forked, so each process keeps the request that names the language and years.
    pool = multiprocessing.get_context("fork").Pool(WORKBOOKS_AT_ONCE, _prepare, (tables, clause, values))
    # Workbooks are already compressed.
    with pool, zipfile.ZipFile(path, "w", zipfile.ZIP_STORED) as archive:
        for done, (ticker, workbook) in enumerate(pool.imap(_company, tickers, chunksize=4), 1):
            archive.writestr(f"{ticker}.xlsx", workbook)
            export_jobs.report(done, len(tickers))


def statement_book(job, path: Path, tickers: list[str]) -> dict:
    """Every company in one workbook: a sheet per statement, labels over the column names."""
    clause, values = downloads._period_sql()
    wanted = request.args["tables"].split(",")
    titles = {table: title for _, table, title in (*statement_fields.FINANCIAL_TABLES, downloads.STOCK_METRICS_TABLE,
                                                   downloads.STOCK_METRICS_HISTORY_TABLE)}
    book, described, count = None, [], 0
    with sqlite3.connect(f"{Path(db_file('financials')).resolve().as_uri()}?mode=ro", uri=True) as connection:
        connection.execute("CREATE TEMP TABLE selected_financial_tickers (ticker TEXT PRIMARY KEY)")
        connection.executemany("INSERT INTO selected_financial_tickers VALUES (?)", [(ticker,) for ticker in tickers])
        for table in (table for table in titles if table in wanted):
            if table.startswith("stock_metrics"):
                found, columns, rows = metrics.metric_table(table, tickers)
                identifiers = columns[:len(columns) - len(found)]
                variables = statements.metric_variable_rows(found)
            else:
                identifiers = statement_fields.CSV_METADATA_HEADERS
                labels = {**statement_fields.database_financial_labels(connection, table), **statement_fields.financial_labels(table)}
                found = statement_fields.export_fields(connection, table, clause, values)
                variables = statements.variable_rows(found, labels)
                rows = statements.financial_records(connection, table, found, clause, values)
            if not found:
                continue
            common = [(name, label, "", "") for name, label in variable_labels(identifiers).items()]
            header = [*identifiers, *(variable[0] for variable in variables)]
            assert len(header) <= EXCEL_COLUMNS
            whole = {"VND", "shares"}
            options = dict(
                name=titles[table], frozen=min(4, len(identifiers)),
                formats=[*({"published_date": "dd/mm/yyyy"}.get(name, "") for name in identifiers),
                         *("#,##0" if unit in whole or not table.startswith("stock_metrics") and unit != "%" else "#,##0.00"
                           for _, _, unit, _ in variables)],
                widths=[*(12 for _ in identifiers), *(22 for _ in variables)],
                above=[[label + (f" ({unit})" if unit else "") for _, label, unit, _ in (*common, *variables)]])
            if book is None:
                book = Book(path, header, **options)
            else:
                book.table(header, **options)
            described += [(titles[table], *row) for row in (*common, *variables)]
            for row in rows:
                book.add(row)
                count += 1
                if count % 500 == 0:
                    job.step(rows=count)
    if not count:
        raise NoData
    sheets = book.sheets
    book.table(["Sheet", "Variable", "Label", "Unit", "Vietcap code"], name="Field Dictionary", widths=[24, 34, 80, 12, 14])
    for row in described:
        book.add(row)
    book.close()
    return {"rows": count, "sheets": sheets, "cut": book.cut}
