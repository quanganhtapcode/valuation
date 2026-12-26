from backend.services.export_labels import language, variable_labels
from flask import Blueprint, jsonify, request, redirect, send_file
import logging
import os
import time
import io
import json
import sqlite3
import tempfile
import zipfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import wraps
from datetime import datetime
from pathlib import Path
from backend.utils import get_client_ip, validate_stock_symbol
from backend.r2 import get_r2_client
from backend.db import ROOT, db_file
from backend.services import export_jobs
from backend.market_standard import exchange_code
from backend.services.financial_export.fields import (
    CSV_METADATA_HEADERS,
    FINANCIAL_TABLES,
    FINANCIAL_TABLE_BY_ID,
    STOCK_METRICS_HISTORY_TABLE,
    STOCK_METRICS_TABLE,
    database_financial_labels,
    export_fields,
    financial_labels,
)
from backend.services.financial_export.metrics import (
    append_metric_source_note,
    write_stock_metrics_csv,
    write_stock_metrics_history_csv,
    write_stock_metrics_history_worksheet,
    write_stock_metrics_worksheet,
)
from backend.services.financial_export.statements import (
    append_financial_worksheet_rows,
    csv_readme,
    csv_readme_section,
    csv_variable_names,
    style_single_ticker_worksheet,
    write_financial_csv,
    write_financial_stata,
)



download_bp = Blueprint('download', __name__)


logger = logging.getLogger(__name__)


# Level 1 provides most of the compression benefit for tabular CSV while using
# substantially less CPU than the default level 6. Exports run alongside the
# public market API, so keeping this path CPU-light matters more than a
# marginally smaller download.
EXPORT_ZIP_COMPRESSLEVEL = 1


# Bulk exports are built in their own folder so files that outlive a request
# (worker killed mid-export, direct calls from scripts) can be swept later.
EXPORT_TEMP_DIR = ROOT / "data" / "export-tmp"


# Longer than the gunicorn --timeout (600s), so no in-flight export is removed.
EXPORT_TEMP_MAX_AGE_SECONDS = 60 * 60




def _new_export_temp_path(prefix: str, suffix: str) -> str:
    """Create an empty export file and remove stale ones left by earlier requests."""
    EXPORT_TEMP_DIR.mkdir(mode=0o700, exist_ok=True)
    cutoff = time.time() - EXPORT_TEMP_MAX_AGE_SECONDS
    for stale in EXPORT_TEMP_DIR.iterdir():
        try:
            if stale.is_file() and stale.stat().st_mtime < cutoff:
                stale.unlink()
        except OSError:
            pass
    return tempfile.NamedTemporaryFile(prefix=prefix, suffix=suffix, dir=EXPORT_TEMP_DIR, delete=False).name




def _selected_market_tickers() -> list[str]:
    catalog_path = ROOT / "frontend-next" / "public" / "ticker_data.json"
    try:
        payload = json.loads(catalog_path.read_text(encoding="utf-8"))
    except Exception:
        return []
    items = payload.get("tickers", []) if isinstance(payload, dict) else []
    scope = (request.args.get("scope") or "ticker").strip().lower()
    exchanges = {exchange_code(item) for item in (request.args.get("exchanges") or "").split(",") if item.strip()}
    sectors = {item.strip() for item in (request.args.get("sectors") or "").split(",") if item.strip()}
    requested = {item.strip().upper() for item in (request.args.get("tickers") or "").split(",") if item.strip()}
    result: list[str] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        ticker = str(item.get("symbol") or "").strip().upper()
        if not ticker:
            continue
        if scope == "ticker" and requested and ticker not in requested:
            continue
        if scope in {"market", "industry"} and exchanges and exchange_code(item.get("exchange")) not in exchanges:
            continue
        if scope == "industry" and sectors and str(item.get("sector") or "") not in sectors:
            continue
        if scope == "ticker" and requested and ticker in requested:
            result.append(ticker)
        elif scope in {"market", "industry"}:
            result.append(ticker)
    return sorted(set(result))




@download_bp.route("/api/financial-year-range")
def financial_year_range():
    """Return the available statement years from the same DB used by exports."""
    db_path = Path(db_file("financials")).resolve()
    try:
        with sqlite3.connect(db_path.as_uri() + "?mode=ro", uri=True) as connection:
            queries = [
                f"SELECT MIN(year_report) AS first_year, MAX(year_report) AS last_year "
                f"FROM {table} WHERE year_report > 0"
                for _, table, _ in FINANCIAL_TABLES
            ]
            first_year, last_year = connection.execute(
                "SELECT MIN(first_year), MAX(last_year) FROM (" + " UNION ALL ".join(queries) + ")"
            ).fetchone()
        if first_year is None:
            return jsonify({"error": "No financial statement years available"}), 404
        response = jsonify({"first_year": first_year, "last_year": last_year})
        response.headers["Cache-Control"] = "public, max-age=3600"
        return response
    except sqlite3.Error:
        logger.exception("Unable to read financial statement year range")
        return jsonify({"error": "Financial statement years temporarily unavailable"}), 503




def _period_sql(alias: str = "f") -> tuple[str, list[int | str]]:
    kind = (request.args.get("period_kind") or "year").strip().lower()
    try:
        from_year = int(request.args.get("from_year") or 2020)
        to_year = int(request.args.get("to_year") or datetime.utcnow().year)
    except ValueError:
        raise ValueError("Invalid year range")
    if from_year > to_year:
        raise ValueError("from_year must not be greater than to_year")
    if kind == "quarter":
        from_quarter = int(request.args.get("from_quarter") or 1)
        to_quarter = int(request.args.get("to_quarter") or 4)
        if not 1 <= from_quarter <= 4 or not 1 <= to_quarter <= 4:
            raise ValueError("Quarter must be between 1 and 4")
        return (
            f"{alias}.period_kind = 'QUARTER' AND "
            f"({alias}.year_report * 4 + {alias}.quarter_report) BETWEEN ? AND ?",
            [from_year * 4 + from_quarter, to_year * 4 + to_quarter],
        )
    if kind == "all":
        return f"{alias}.year_report BETWEEN ? AND ?", [from_year, to_year]
    return f"{alias}.period_kind = 'YEAR' AND {alias}.year_report BETWEEN ? AND ?", [from_year, to_year]




def _company_workbook(connection, ticker, selected_tables, period_clause, period_params):
    from openpyxl import Workbook

    workbook = Workbook()
    workbook.remove(workbook.active)
    for _, table, sheet_name in selected_tables:
        worksheet = workbook.create_sheet(sheet_name[:31])
        if table == "stock_metrics":
            write_stock_metrics_worksheet(worksheet, [ticker], True)
            append_metric_source_note(worksheet)
        elif table == "stock_metrics_history":
            write_stock_metrics_history_worksheet(worksheet, [ticker])
            append_metric_source_note(worksheet)
        else:
            style_single_ticker_worksheet(connection, worksheet, ticker, table, period_clause, period_params)
    return workbook


def _write_company_workbooks(path, connection, tickers, selected_tables, period_clause, period_params) -> None:
    """One Vietcap-style workbook per company with statements in the period, in one ZIP."""
    statements = [table for _, table, _ in selected_tables if not table.startswith("stock_metrics")]
    if statements:
        found = {row[0] for table in statements for row in connection.execute(
            f"SELECT DISTINCT f.ticker FROM {table} f JOIN selected_financial_tickers t ON t.ticker = f.ticker "
            f"WHERE {period_clause}", period_params)}
        tickers = [ticker for ticker in tickers if ticker in found]
    if not tickers:
        raise ValueError("No data matches the selected scope")
    # Workbooks are already compressed.
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_STORED) as archive:
        for index, ticker in enumerate(tickers):
            export_jobs.report(index, len(tickers))
            buffer = io.BytesIO()
            _company_workbook(connection, ticker, selected_tables, period_clause, period_params).save(buffer)
            archive.writestr(f"{ticker}.xlsx", buffer.getvalue())


def financial_bulk_export():
    """Export selected financial statements without sending thousands of API requests from the browser."""
    if language() not in ("vi", "en"):
        return jsonify({"success": False, "error": "label_lang must be vi or en."}), 400
    temporary_paths: list[str] = []
    try:
        tickers = _selected_market_tickers()
        if not tickers:
            return jsonify({"success": False, "error": "No tickers matched the selected scope"}), 400
        period_clause, period_params = _period_sql()
        db_path = db_file("financials")
        connection = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        try:
            connection.execute("CREATE TEMP TABLE selected_financial_tickers (ticker TEXT PRIMARY KEY)")
            connection.executemany("INSERT INTO selected_financial_tickers(ticker) VALUES (?)", [(ticker,) for ticker in tickers])
            requested_format = (request.args.get("format") or "csv").lower()
            requested_tables = [
                item.strip().lower()
                for item in (request.args.get("tables") or "").split(",")
                if item.strip()
            ]
            selected_tables = [
                FINANCIAL_TABLE_BY_ID[item]
                for item in requested_tables
                if item in FINANCIAL_TABLE_BY_ID
            ]
            if "stock_metrics" in requested_tables:
                selected_tables.append(STOCK_METRICS_TABLE)
            if "stock_metrics_history" in requested_tables:
                selected_tables.append(STOCK_METRICS_HISTORY_TABLE)
            if not selected_tables:
                selected_tables = list(FINANCIAL_TABLES)
            if requested_format == "dta":
                single = len(selected_tables) == 1
                suffix = ".dta" if single else ".zip"
                output_path = _new_export_temp_path("financial-export-", suffix)
                temporary_paths.append(output_path)
                if single:
                    table = selected_tables[0][1]
                    write_financial_stata(output_path, connection, table, tickers, period_clause, period_params)
                    download_name = f"{table}.dta"
                    mimetype = "application/octet-stream"
                else:
                    with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_DEFLATED,
                                         compresslevel=EXPORT_ZIP_COMPRESSLEVEL) as archive:
                        for _, table, _ in dict.fromkeys(selected_tables):
                            with tempfile.TemporaryFile(dir=EXPORT_TEMP_DIR) as buffer:
                                write_financial_stata(buffer, connection, table, tickers, period_clause, period_params)
                                buffer.seek(0)
                                with archive.open(f"{table}.dta", "w") as member:
                                    while chunk := buffer.read(1024 * 1024):
                                        member.write(chunk)
                    download_name = "financial-statements.zip"
                    mimetype = "application/zip"
            elif requested_format == "xlsx" and request.args.get("delivery") == "zip":
                output_path = _new_export_temp_path("financial-export-", ".zip")
                temporary_paths.append(output_path)
                _write_company_workbooks(output_path, connection, tickers, selected_tables, period_clause, period_params)
                download_name = "financial-statements-excel.zip"
                mimetype = "application/zip"
            elif requested_format == "xlsx":
                from openpyxl import Workbook
                output_path = _new_export_temp_path("financial-export-", ".xlsx")
                temporary_paths.append(output_path)
                single_ticker = len(tickers) == 1
                if single_ticker:
                    workbook = _company_workbook(connection, tickers[0], selected_tables, period_clause, period_params)
                    selected_tables = []
                else:
                    workbook = Workbook(write_only=True)
                dictionary_rows = []
                for _, table, sheet_name in selected_tables:
                    worksheet = workbook.create_sheet(sheet_name[:31])
                    if table == "stock_metrics":
                        write_stock_metrics_worksheet(worksheet, tickers, False)
                        append_metric_source_note(worksheet)
                        continue
                    if table == "stock_metrics_history":
                        write_stock_metrics_history_worksheet(worksheet, tickers)
                        append_metric_source_note(worksheet)
                        continue
                    labels = {
                        **database_financial_labels(connection, table),
                        **financial_labels(table),
                    }
                    fields = export_fields(connection, table, period_clause, period_params)
                    append_financial_worksheet_rows(
                        worksheet, connection, table, fields, period_clause, period_params,
                    )
                    dictionary_rows.extend((sheet_name, key, value)
                                           for key, value in variable_labels(CSV_METADATA_HEADERS).items())
                    dictionary_rows.extend(
                        (sheet_name, name, labels.get(field, field))
                        for name, field in zip(csv_variable_names(fields), fields)
                    )
                if dictionary_rows:
                    dictionary = workbook.create_sheet("Field Dictionary")
                    dictionary.column_dimensions["A"].width = 24
                    dictionary.column_dimensions["B"].width = 20
                    dictionary.column_dimensions["C"].width = 80
                    dictionary.append(["Sheet", "Field code", "Display label"])
                    for row in dictionary_rows:
                        dictionary.append(row)
                workbook.save(output_path)
                download_name = "financial-statements.xlsx"
                mimetype = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            else:
                output_path = _new_export_temp_path("financial-export-", ".zip")
                temporary_paths.append(output_path)
                with zipfile.ZipFile(
                    output_path, "w", compression=zipfile.ZIP_DEFLATED,
                    compresslevel=EXPORT_ZIP_COMPRESSLEVEL,
                ) as archive:
                    statement_sections: list[str] = []
                    metric_tables: list[str] = []
                    for _, table, filename in selected_tables:
                        member_name = f"{filename}.csv"
                        with archive.open(member_name, "w") as binary_handle:
                            with io.TextIOWrapper(binary_handle, encoding="utf-8-sig", newline="") as handle:
                                if table == "stock_metrics":
                                    write_stock_metrics_csv(handle, tickers)
                                    metric_tables.append(table)
                                elif table == "stock_metrics_history":
                                    write_stock_metrics_history_csv(handle, tickers)
                                    metric_tables.append(table)
                                else:
                                    labels = {
                                        **database_financial_labels(connection, table),
                                        **financial_labels(table),
                                    }
                                    fields = export_fields(connection, table, period_clause, period_params)
                                    write_financial_csv(connection, table, fields, labels, period_clause, period_params, handle)
                                    statement_sections.append(csv_readme_section(filename, fields, labels))
                    archive.writestr("README.md", csv_readme(metric_tables, statement_sections).encode("utf-8"))
                download_name = "financial-statements.zip"
                mimetype = "application/zip"
        finally:
            connection.close()
        response = send_file(output_path, as_attachment=True, download_name=download_name, mimetype=mimetype)
        def cleanup() -> None:
            for path in temporary_paths:
                try:
                    os.unlink(path)
                except OSError:
                    pass
        # Keep the file only while the response is open. This callback also
        # runs when the browser closes the tab or cancels the download.
        response.direct_passthrough = False
        response.call_on_close(cleanup)
        return response
    except ValueError as exc:
        for path in temporary_paths:
            try:
                os.unlink(path)
            except OSError:
                pass
        return jsonify({"success": False, "error": str(exc)}), 400
    except Exception as exc:
        logger.exception("Bulk financial export failed")
        for path in temporary_paths:
            try:
                os.unlink(path)
            except OSError:
                pass
        return jsonify({"success": False, "error": str(exc)}), 500
    except BaseException:
        # Greenlet kill or worker shutdown while building: don't leave the file.
        for path in temporary_paths:
            try:
                os.unlink(path)
            except OSError:
                pass
        raise



# Download rate limiting - track downloads per IP
download_tracker = defaultdict(list)


DOWNLOAD_LIMIT = 20  # Max downloads per IP per window


DOWNLOAD_WINDOW = 3600  # 1 hour window (in seconds)


# A market XLSX delivery is intentionally split into one file per ticker. Such
# a session exceeds the normal download-count limit, but is paced so it cannot
# turn into a burst that monopolizes the API.
INDIVIDUAL_EXPORT_MIN_INTERVAL = 1.0


individual_export_last_request: dict[str, float] = {}


PRESIGNED_URL_EXPIRES_SECONDS = int(os.getenv("R2_PRESIGNED_EXPIRES_SECONDS", "900"))



def rate_limit_download(f):
    """Decorator to implement rate limiting for downloads"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # Use centralized IP detection
        client_ip = get_client_ip()
        
        current_time = time.time()

        is_paced_individual_export = (
            request.path.endswith("/financial-bulk-export")
            and request.args.get("delivery") == "individual"
            and len([item for item in (request.args.get("tickers") or "").split(",") if item.strip()]) == 1
        )
        if is_paced_individual_export:
            previous_request = individual_export_last_request.get(client_ip, 0.0)
            elapsed = current_time - previous_request
            if elapsed < INDIVIDUAL_EXPORT_MIN_INTERVAL:
                retry_after = max(1, int(INDIVIDUAL_EXPORT_MIN_INTERVAL - elapsed + 0.999))
                response = jsonify({
                    "error": "Individual export is temporarily paced",
                    "retry_after": retry_after,
                })
                response.status_code = 429
                response.headers["Retry-After"] = str(retry_after)
                return response
            individual_export_last_request[client_ip] = current_time
            return f(*args, **kwargs)
        # Clean up old download records (outside the time window)
        download_tracker[client_ip] = [
            timestamp for timestamp in download_tracker[client_ip]
            if current_time - timestamp < DOWNLOAD_WINDOW
        ]
        
        # Check if IP has exceeded the limit
        if len(download_tracker[client_ip]) >= DOWNLOAD_LIMIT:
            oldest_download = download_tracker[client_ip][0]
            time_until_reset = DOWNLOAD_WINDOW - (current_time - oldest_download)
            
            logger.warning(f"Rate limit exceeded for IP {client_ip}: {len(download_tracker[client_ip])} downloads in window")
            
            return jsonify({
                'error': 'Rate limit exceeded',
                'message': f'You have exceeded the download limit of {DOWNLOAD_LIMIT} files per hour. Please try again later.',
                'retry_after': int(time_until_reset),
                'retry_after_minutes': round(time_until_reset / 60, 1)
            }), 429  # 429 Too Many Requests
        
        # Record this download
        download_tracker[client_ip].append(current_time)
        
        logger.info(f"Download request from IP {client_ip}: {len(download_tracker[client_ip])}/{DOWNLOAD_LIMIT} in current window")
        
        return f(*args, **kwargs)
    return decorated_function




# The browser and most proxies give up on a silent request after about 100 seconds.
EXPORT_WAIT_SECONDS = 90


def _export_error(result: dict | None):
    if not result:
        return jsonify({"success": False, "error": "The export stopped. Please try again."}), 503
    return jsonify({"success": False, "error": result.get("error") or "Export failed"}), result.get("status", 500)


def _busy():
    response = jsonify({"success": False, "error": "Too many exports are being prepared. Please try again shortly."})
    response.status_code = 503
    response.headers["Retry-After"] = "30"
    return response


def deliver_export(kind: str):
    """Answer a direct download with a file built outside this web worker."""
    try:
        key, _ = export_jobs.start(kind, request.query_string.decode("utf-8", "replace"))
    except export_jobs.TooBusy:
        return _busy()
    result = export_jobs.wait(key, EXPORT_WAIT_SECONDS)
    if result and result["state"] == "ready":
        return _export_file(key, result)
    if not result or result["state"] == "failed":
        return _export_error(result)
    response = jsonify({"success": False, "error": "This file is still being prepared. Request the same URL again shortly."})
    response.status_code = 503
    response.headers["Retry-After"] = "30"
    return response


def _export_file(key: str, result: dict):
    path = export_jobs.local_file(key)
    if path is None:
        url = export_jobs.remote_url(result)
        return redirect(url, code=302) if url else _export_error(None)
    response = send_file(path, as_attachment=True, download_name=result["name"], mimetype=result["type"])
    response.direct_passthrough = False
    response.headers["Cache-Control"] = "no-store"
    if result.get("rows"):
        response.headers["X-Export-Rows"] = result["rows"]
    return response


def financial_export_route():
    # One company takes a fraction of a second; everything else is built outside the web worker.
    symbols = [item for item in (request.args.get("tickers") or "").split(",") if item.strip()]
    if (request.args.get("scope") or "ticker").strip().lower() == "ticker" and len(symbols) == 1:
        return financial_bulk_export()
    return deliver_export("financials")


download_bp.route("/api/financial-bulk-export")(rate_limit_download(financial_export_route))


@download_bp.route("/api/exports/jobs")
def export_job():
    """Start an export, or follow one: repeat the same request until it is ready. Query: kind + the export's own."""
    kind = request.args.get("kind", "financials")
    if kind not in {"financials", "market", "archive"} or language() not in ("vi", "en"):
        return jsonify({"success": False, "error": "kind must be financials, market or archive; label_lang vi or en"}), 400
    query = request.query_string.decode("utf-8", "replace")
    current = export_jobs.status(export_jobs.job_key(kind, query))
    if current is None or current["state"] == "failed":
        # Only new work counts towards the download limit, not the progress checks.
        try:
            started = rate_limit_download(lambda: jsonify(export_jobs.start(kind, query)[1]))()
        except export_jobs.TooBusy:
            return _busy()
        response, code = started if isinstance(started, tuple) else (started, started.status_code)
        if code != 200:
            return started
        current = response.get_json()
    if current["state"] == "failed":
        return _export_error(current)
    # start() also marks a ready file as still wanted.
    key, current = export_jobs.start(kind, query)
    payload = {name: current.get(name) for name in ("state", "done", "total", "name", "size", "rows") if current.get(name) is not None}
    if current["state"] == "ready":
        payload["url"] = export_jobs.remote_url(current) or f"/api/exports/files/{key}"
    response = jsonify(payload)
    response.headers["Cache-Control"] = "no-store"
    return response


@download_bp.route("/api/exports/packs")
def export_packs():
    """Downloads of the whole market, with the size of those already prepared."""
    if language() not in ("vi", "en"):
        return jsonify({"success": False, "error": "label_lang must be vi or en"}), 400
    result = []
    for pack in export_jobs.packs(language()):
        current = export_jobs.status(export_jobs.job_key(pack["kind"], pack["query"])) or {}
        ready = current.get("state") == "ready"
        updated = export_jobs.vietcap_updated() if pack["kind"] == "archive" else current.get("at")
        result.append({**pack, "ready": ready, "updated": updated, **({"size": current["size"]} if ready else {})})
    response = jsonify(result)
    response.headers["Cache-Control"] = "no-store"
    return response


@download_bp.route("/api/exports/files/<key>")
def export_file(key: str):
    current = export_jobs.status(key) if len(key) == 32 and key.isalnum() else None
    if not current or current["state"] != "ready":
        return jsonify({"success": False, "error": "File not found"}), 404
    return _export_file(key, current)




def stock_excel_manifest():
    """Return direct R2 URLs so the browser can download files into a folder."""
    try:
        tickers = _selected_market_tickers()
        if not tickers:
            return jsonify({"success": False, "error": "No tickers matched the selected scope"}), 400
        r2_client = get_r2_client()
        if not r2_client.is_configured:
            return jsonify({"success": False, "error": "R2 is not configured"}), 503

        existing_keys: set[str] = set()
        paginator = r2_client._client.get_paginator("list_objects_v2")
        for page in paginator.paginate(Bucket=r2_client.bucket_name, Prefix=f"{r2_client.excel_folder}/"):
            existing_keys.update(str(item.get("Key")) for item in page.get("Contents", []) if item.get("Key"))

        files = []
        missing = []
        for ticker in tickers:
            key = r2_client._get_excel_key(ticker)
            if key not in existing_keys:
                missing.append(ticker)
                continue
            url = r2_client._client.generate_presigned_url(
                "get_object",
                Params={
                    "Bucket": r2_client.bucket_name,
                    "Key": key,
                    "ResponseContentDisposition": f'attachment; filename="{ticker}.xlsx"',
                },
                ExpiresIn=PRESIGNED_URL_EXPIRES_SECONDS,
            )
            files.append({"ticker": ticker, "filename": f"{ticker}.xlsx", "url": url})

        if not files:
            return jsonify({"success": False, "error": "No original Vietcap Excel files found in R2"}), 404
        return jsonify({
            "success": True,
            "files": files,
            "count": len(files),
            "missing": missing,
        })
    except Exception as exc:
        logger.exception("Original Excel manifest failed")
        return jsonify({"success": False, "error": str(exc)}), 500




download_bp.route("/api/stock/excel-manifest")(rate_limit_download(stock_excel_manifest))




@download_bp.route("/api/stock/excel-bulk")
@rate_limit_download
def stock_excel_archive():
    return deliver_export("archive")


def stock_excel_bulk():
    """Bundle original Vietcap Excel files from R2 for a selected market scope."""
    temporary_path: str | None = None
    try:
        tickers = _selected_market_tickers()
        if not tickers:
            return jsonify({"success": False, "error": "No tickers matched the selected scope"}), 400
        r2_client = get_r2_client()
        if not r2_client.is_configured:
            return jsonify({"success": False, "error": "R2 is not configured"}), 503
        temporary_path = _new_export_temp_path("vietcap-excel-", ".zip")
        def fetch(ticker: str) -> bytes | None:
            try:
                response = r2_client._client.get_object(Bucket=r2_client.bucket_name, Key=r2_client._get_excel_key(ticker))
                with response["Body"] as body:
                    return body.read()
            except r2_client._client.exceptions.NoSuchKey:
                # Any other error fails the export: the file is reused, so it must be complete.
                return None

        missing = []
        with zipfile.ZipFile(temporary_path, "w", compression=zipfile.ZIP_STORED) as archive:
            for start in range(0, len(tickers), 32):
                export_jobs.report(start, len(tickers))
                batch = tickers[start:start + 32]
                with ThreadPoolExecutor(8) as pool:
                    for ticker, content in zip(batch, pool.map(fetch, batch)):
                        if content is None:
                            missing.append(ticker)
                        else:
                            archive.writestr(f"{ticker}.xlsx", content)
            if missing:
                archive.writestr("MISSING.txt", "No Vietcap file yet:\n" + "\n".join(missing) + "\n")
        if len(missing) == len(tickers):
            raise FileNotFoundError("No original Vietcap Excel files found in R2")
        response = send_file(temporary_path, as_attachment=True, download_name="vietcap-excel-original.zip", mimetype="application/zip")
        def cleanup() -> None:
            try:
                os.unlink(temporary_path)
            except OSError:
                pass
        response.call_on_close(cleanup)
        return response
    except FileNotFoundError as exc:
        if temporary_path:
            try:
                os.unlink(temporary_path)
            except OSError:
                pass
        return jsonify({"success": False, "error": str(exc)}), 404
    except Exception as exc:
        logger.exception("Bulk original Excel export failed")
        if temporary_path:
            try:
                os.unlink(temporary_path)
            except OSError:
                pass
        return jsonify({"success": False, "error": str(exc)}), 500



@download_bp.route("/api/stock/excel/<symbol>")
def api_stock_excel_url(symbol):
    """Returns the download URL for a stock's Excel file (JSON response for frontend)"""
    try:
        # Validate symbol
        is_valid, clean_symbol = validate_stock_symbol(symbol)
        if not is_valid:
            return jsonify({"success": False, "error": "Invalid symbol"}), 400
            
        # 1. Try R2 First for optimized direct download
        r2_client = get_r2_client()
        if r2_client.is_configured:
            # Generate presigned URL
            presigned_result = r2_client.get_presigned_url(
                clean_symbol,
                expires_in=PRESIGNED_URL_EXPIRES_SECONDS,
            )
            
            if presigned_result.get('success'):
                # Return the Cloudflare CDN url directly!
                return jsonify({
                    "success": True,
                    "url": presigned_result['url']
                })
            elif presigned_result.get('not_found'):
                return jsonify({
                    "success": False, 
                    "error": f"Không tìm thấy file dữ liệu Excel cho {clean_symbol}"
                }), 404
        
        # 2. Fallback (If R2 is down or not configured)
        return jsonify({
            "success": True,
            "url": f"/api/download/{clean_symbol}"
        })
    except Exception as exc:
        logger.error(f"API /stock/excel error {symbol}: {exc}")
        return jsonify({"success": False, "error": str(exc)}), 500



@download_bp.route('/api/download/<ticker>')
@rate_limit_download
def download_financial_data(ticker):
    """Download financial statement Excel file for a specific ticker
    
    Storage: Cloudflare R2 (with local fallback)
    Security: Pre-signed URLs with configurable expiration (default 15 minutes)
    
    Rate limits:
    - Maximum 20 downloads per IP per hour
    - Returns 429 status code when limit exceeded
    - CORS restricted to official domains
    """
    try:
        # Use centralized validation
        is_valid, result = validate_stock_symbol(ticker)
        if not is_valid:
            logger.warning(f"Invalid ticker from {get_client_ip()}: {ticker} - {result}")
            return jsonify({
                'error': 'Invalid ticker',
                'message': result
            }), 400
        
        # Use validated/sanitized ticker
        ticker = result
        client_ip = get_client_ip()
        proxy_mode = request.args.get('proxy', '').strip().lower() in {'1', 'true', 'yes'}
        
        # Try R2 first (primary storage)
        r2_client = get_r2_client()
        if r2_client.is_configured:
            if proxy_mode:
                # Same-origin proxy mode for browser fetch/XHR (avoids R2 CORS issues)
                download = r2_client.download_excel(ticker)
                if download.get('success') and download.get('content'):
                    logger.info(f"R2 proxy download for {ticker} to {client_ip}")
                    return send_file(
                        io.BytesIO(download['content']),
                        as_attachment=True,
                        download_name=f'{ticker}.xlsx',
                        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
                    )
                if not download.get('not_found'):
                    logger.warning(f"R2 proxy download failed for {ticker}: {download.get('error')}")

            # Redirect to pre-signed URL (user downloads directly from R2 CDN)
            # CORS is configured on R2 bucket to allow valuation.quanganh.org
            presigned_result = r2_client.get_presigned_url(
                ticker,
                expires_in=PRESIGNED_URL_EXPIRES_SECONDS,
            )
            
            if presigned_result['success']:
                logger.info(f"R2 redirect for {ticker} to {client_ip}")
                return redirect(presigned_result['url'], code=302)
            elif presigned_result.get('not_found'):
                # File not in R2, try local fallback
                pass
            else:
                # R2 error, log and try local fallback
                logger.warning(f"R2 presigned URL failed for {ticker}: {presigned_result.get('error')}")
        
        # Fallback: Local file system (for backwards compatibility)
        # Note: We assume 'data/' is relative to the project root, which is one level up from 'backend/'
        # but 'backend/routes/' is two levels down.
        # Adjusted path logic:
        # __file__ is in backend/routes/downloads.py
        # os.path.dirname(__file__) -> backend/routes
        # os.path.dirname(...) -> backend
        # os.path.dirname(...) -> root
        # root/data -> data folder
        script_dir = os.path.dirname(os.path.abspath(__file__))
        data_folder = os.path.join(os.path.dirname(os.path.dirname(script_dir)), 'data')
        file_path = os.path.join(data_folder, f'{ticker}.xlsx')
        
        if os.path.exists(file_path):
            file_size = os.path.getsize(file_path)
            logger.info(f"Local fallback for {ticker} ({file_size} bytes) to {client_ip}")
            return send_file(
                file_path,
                as_attachment=True,
                download_name=f'{ticker}.xlsx',
                mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
            )
        
        # File not found in R2 or local
        logger.warning(f"Financial data not found for {ticker} (R2 and local)")
        return jsonify({
            'error': 'File not found',
            'message': f'Financial data for {ticker} is not available. The ticker may not exist or data has not been collected yet.',
            'ticker': ticker
        }), 404
        
    except Exception as e:
        logger.error(f"Error serving file for {ticker}: {e}")
        return jsonify({
            'error': 'Server error',
            'message': f'An error occurred while processing your download: {str(e)}',
            'ticker': ticker
        }), 500



@download_bp.route("/api/stats/downloads")
def get_download_stats():
    """Get download stats (admin only ideally, but public for now)"""
    try:
        # Check simple auth via header if needed, for now open
        stats = {
            "total_active_ips": len(download_tracker),
            "window_seconds": DOWNLOAD_WINDOW,
            "limit": DOWNLOAD_LIMIT,
            "active_ips": []
        }
        
        current_time = time.time()
        
        # Get stats for each IP
        for ip, timestamps in download_tracker.items():
            # Clean up old records
            active_downloads = [ts for ts in timestamps if current_time - ts < DOWNLOAD_WINDOW]
            
            if active_downloads:  # Only show IPs with recent activity
                stats["active_ips"].append({
                    "ip": ip,
                    "downloads_in_window": len(active_downloads),
                    "remaining": max(0, DOWNLOAD_LIMIT - len(active_downloads)),
                    "is_rate_limited": len(active_downloads) >= DOWNLOAD_LIMIT,
                    "last_download": datetime.fromtimestamp(active_downloads[-1]).strftime("%Y-%m-%d %H:%M:%S") if active_downloads else None
                })
        
        # Sort by most active
        stats["active_ips"].sort(key=lambda x: x["downloads_in_window"], reverse=True)
        
        return jsonify({
            "success": True,
            "stats": stats
        })
    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500
