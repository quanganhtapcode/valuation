"""Who downloaded what, and when: one row in ``data/export_log.sqlite`` per finished export.

Rows hold visitor IP addresses, so nothing here is served over HTTP. Read them on the server:

    python -m backend.services.export_log                 # last 30 days, newest 20 downloads
    python -m backend.services.export_log --days 7 --last 50
    python -m backend.services.export_log --ip 1.2.3.4
    python -m backend.services.export_log --csv > downloads.csv
"""

from __future__ import annotations

import argparse
import csv
import logging
import os
import sqlite3
import sys
import time
from contextlib import closing
from pathlib import Path

from flask import current_app, request

from backend.db import ROOT
from backend.utils import get_client_ip

logger = logging.getLogger(__name__)

LOG_FILE = ROOT / "data" / "export_log.sqlite"
KEEP_DAYS = 365
COLUMNS = ("at", "ip", "country", "kind", "items", "format", "years", "file", "size", "query", "agent")
# View function -> what was downloaded. "job" routes name their kind in the query.
VIEWS = {
    "export_job": "job",
    "financial_export_route": "financials",
    "export_market_route": "market",
    "api_events_export": "events",
    "stock_excel_archive": "vietcap",
    "stock_excel_manifest": "vietcap",
    "api_stock_excel_url": "vietcap",
    "download_financial_data": "vietcap",
}


def _connect() -> sqlite3.Connection:
    if not LOG_FILE.exists():
        os.close(os.open(LOG_FILE, os.O_CREAT | os.O_WRONLY, 0o600))
    connection = sqlite3.connect(LOG_FILE, timeout=2)
    connection.execute("CREATE TABLE IF NOT EXISTS exports (at TEXT, ip TEXT, country TEXT, kind TEXT, items TEXT, "
                       "format TEXT, years TEXT, file TEXT, size INTEGER, query TEXT, agent TEXT)")
    connection.execute("CREATE INDEX IF NOT EXISTS exports_at ON exports (at)")
    return connection


def _row(response) -> tuple | None:
    view = current_app.view_functions.get(request.endpoint or "")
    kind = VIEWS.get(getattr(view, "__name__", ""))
    if kind is None or request.method != "GET" or response.status_code not in (200, 302):
        return None
    args = request.args
    name = response.headers.get("Content-Disposition", "").partition("filename=")[2].split(";")[0].strip('"')
    size = response.content_length if name else None
    if response.is_json:
        # A link to the file. Progress checks have no link yet; /api/download logs its own.
        body = response.get_json(silent=True) or {}
        if not (body.get("url") or body.get("files")) or str(body.get("url")).startswith("/api/download/"):
            return None
        name, size = body.get("name", name), body.get("size")
    if kind == "job":
        kind = args.get("kind", "financials")
    symbol = (request.view_args or {}).get("symbol") or (request.view_args or {}).get("ticker")
    items = symbol or args.get("tickers") or args.get("symbols") or args.get("sectors") or args.get("exchanges") or ""
    if args.get("dataset"):
        items = f"{args['dataset']} {items}".strip()
    dates = [args.get(key, "") for key in (("from_year", "to_year") if "from_year" in args else
                                           ("fromDate", "toDate") if "fromDate" in args else ("from", "to"))]
    vietcap = kind in {"vietcap", "archive"}
    agent = request.headers.get("User-Agent", "")
    return (
        time.strftime("%Y-%m-%d %H:%M:%S"), get_client_ip(),
        # Behind the website's proxy this is the country of the proxy.
        "" if agent == "Next.js API Proxy" else request.headers.get("CF-IPCountry", ""),
        "vietcap" if vietcap else kind, items.upper()[:500] if vietcap or kind == "financials" else items[:500],
        "xlsx" if vietcap or kind == "events" else args.get("format", "csv"),
        ("-" if "from_year" in args else " to ").join(dates) if any(dates) else "", name or (f"{symbol.upper()}.xlsx" if symbol else ""), size,
        request.query_string.decode("utf-8", "replace")[:1000], agent[:200],
    )


def record(response):
    """After-request hook. A logging problem must never cost the visitor their file."""
    try:
        row = _row(response)
        if row:
            with closing(_connect()) as connection, connection:
                connection.execute(f"INSERT INTO exports VALUES ({','.join('?' * len(COLUMNS))})", row)
                connection.execute("DELETE FROM exports WHERE at < datetime('now', 'localtime', ?)", (f"-{KEEP_DAYS} days",))
    except Exception:
        logger.exception("Could not log an export")
    return response


def main() -> None:
    parser = argparse.ArgumentParser(description="Show who downloaded what")
    parser.add_argument("--days", type=int, default=30)
    parser.add_argument("--last", type=int, default=20, help="how many recent downloads to list")
    parser.add_argument("--ip", help="only this address")
    parser.add_argument("--csv", action="store_true", help="every column of every download, as CSV")
    options = parser.parse_args()
    where, values = "at >= datetime('now', 'localtime', ?)", [f"-{options.days} days"]
    if options.ip:
        where, values = f"{where} AND ip = ?", [*values, options.ip]
    if not LOG_FILE.exists():
        print("No downloads logged yet.")
        return
    with closing(sqlite3.connect(f"{Path(LOG_FILE).as_uri()}?mode=ro", uri=True)) as connection:
        def rows(sql: str) -> list[tuple]:
            return connection.execute(sql.format(where=where), values).fetchall()

        if options.csv:
            writer = csv.writer(sys.stdout)
            writer.writerow(COLUMNS)
            writer.writerows(rows("SELECT * FROM exports WHERE {where} ORDER BY at"))
            return
        total, people = rows("SELECT COUNT(*), COUNT(DISTINCT ip) FROM exports WHERE {where}")[0]
        print(f"{total} downloads from {people} IP addresses in the last {options.days} days")
        for title, column in (("By day", "substr(at, 1, 10)"), ("By type", "kind || ' ' || format"),
                              ("Most downloaded", "items"), ("By IP", "ip || ' ' || country")):
            order = "1 DESC" if title == "By day" else "2 DESC, 1"
            print(f"\n{title}")
            for value, count in rows(f"SELECT {column}, COUNT(*) FROM exports WHERE {{where}} AND {column} != '' GROUP BY 1 ORDER BY {order} LIMIT 10"):
                print(f"  {count:>5}  {str(value)[:70]}")
        print("\nLatest")
        for at, ip, country, kind, items, fmt, years, size in rows(
                "SELECT at, ip, country, kind, items, format, years, size FROM exports WHERE {where} "
                f"ORDER BY at DESC LIMIT {max(0, options.last)}"):
            weight = f"{size / 1e6:.1f} MB" if size else ""
            print("  " + "  ".join(filter(None, (at, ip, country, kind, items[:40], fmt, years, weight))))


if __name__ == "__main__":
    main()
