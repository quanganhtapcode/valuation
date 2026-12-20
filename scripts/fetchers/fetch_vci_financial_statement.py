#!/usr/bin/env python3
"""Fetch VCI financial statements + metrics into SQLite.

Data sources:
  - GET /v2/company/search-bar?language=1           (symbol universe)
  - GET /v1/company/{SYMBOL}/financial-statement/metrics
  - GET /v1/company/{SYMBOL}/financial-statement?section=...

Outputs:
  - SQLite DB with statement periods, statement values, and mapping metrics
  - JSON file containing raw mapping payload from metrics endpoint
  - JSON file containing symbol universe snapshot used for the run
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import random
import re
import sqlite3
import threading
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import requests

if not __package__:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.financials.storage import ensure_provenance, write_statement


log = logging.getLogger(__name__)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)

SECTIONS = ("BALANCE_SHEET", "INCOME_STATEMENT", "CASH_FLOW", "NOTE")
SEARCH_BAR_URL = "https://iq.vietcap.com.vn/api/iq-insight-service/v2/company/search-bar?language=1"
V1_COMPANY_BASE = "https://iq.vietcap.com.vn/api/iq-insight-service/v1/company"
DEVICE_ID = "".join(f"{random.randrange(256):02x}" for _ in range(12))
HTTP_LOCK = threading.Lock()
FIELD_CODE_RE = re.compile(r"^[a-z]{3}\d+$", re.IGNORECASE)
REQUEST_DELAY_S = 0.0
REQUEST_RETRIES = 3
REQUEST_TIMEOUT_S = 20
REQUEST_DEADLINE: float | None = None

# Wide-format table names per section (mirrors vci_financials.sqlite schema)
SECTION_TABLE_MAP: dict[str, str] = {
    "BALANCE_SHEET": "balance_sheet",
    "INCOME_STATEMENT": "income_statement",
    "CASH_FLOW": "cash_flow",
    "NOTE": "note",
}

NOTE_KEY_COLUMNS = ("ticker", "period_kind", "year_report", "quarter_report")


def _identifier(name: str) -> str:
    """Quote a SQLite identifier originating from a trusted schema lookup."""
    return f'"{name.replace(chr(34), chr(34) * 2)}"'


def _table_columns(conn: sqlite3.Connection, schema: str, table: str) -> list[str]:
    return [row[1] for row in conn.execute(f"PRAGMA {schema}.table_info({_identifier(table)})")]


def _archive_notes(conn: sqlite3.Connection, archive_path: Path) -> None:
    """Keep a durable snapshot of VCI-only notes before the next fetch.

    SSI has no note rows, so it cannot be the fallback source for this section.
    The archive is intentionally separate from the main DB: it also survives a
    full rebuild of ``vci_financials.sqlite``.
    """
    if not conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='note'"
    ).fetchone():
        return
    note_columns = _table_columns(conn, "main", "note")
    if not note_columns or not conn.execute("SELECT 1 FROM note LIMIT 1").fetchone():
        return

    archive_path.parent.mkdir(parents=True, exist_ok=True)
    conn.execute("ATTACH DATABASE ? AS notes_archive", (str(archive_path),))
    try:
        conn.execute("CREATE TABLE IF NOT EXISTS notes_archive.note AS SELECT * FROM main.note WHERE 0")
        archive_columns = set(_table_columns(conn, "notes_archive", "note"))
        for column in note_columns:
            if column not in archive_columns:
                conn.execute(f"ALTER TABLE notes_archive.note ADD COLUMN {_identifier(column)}")
        fields = ", ".join(_identifier(column) for column in note_columns)
        matches = " AND ".join(f"current.{key}=archived.{key}" for key in NOTE_KEY_COLUMNS)
        conn.execute(f"DELETE FROM notes_archive.note AS archived WHERE EXISTS "
                     f"(SELECT 1 FROM main.note AS current WHERE {matches})")
        conn.execute(f"INSERT INTO notes_archive.note ({fields}) SELECT {fields} FROM main.note")

        conn.execute(
            "CREATE TABLE IF NOT EXISTS notes_archive.note_periods AS "
            "SELECT * FROM main.statement_periods WHERE section = 'NOTE' AND 0"
        )
        conn.execute(f"DELETE FROM notes_archive.note_periods AS archived WHERE EXISTS "
                     f"(SELECT 1 FROM main.statement_periods AS current WHERE current.section='NOTE' AND {matches})")
        conn.execute(
            "INSERT INTO notes_archive.note_periods "
            "SELECT * FROM main.statement_periods WHERE section = 'NOTE'"
        )
        conn.execute(
            "CREATE TABLE IF NOT EXISTS notes_archive.note_metrics AS "
            "SELECT * FROM main.statement_metrics WHERE section = 'NOTE' AND 0"
        )
        conn.execute("DELETE FROM notes_archive.note_metrics AS archived WHERE EXISTS "
                     "(SELECT 1 FROM main.statement_metrics AS current WHERE current.section='NOTE' "
                     "AND current.section=archived.section AND current.field=archived.field)")
        conn.execute(
            "INSERT INTO notes_archive.note_metrics "
            "SELECT * FROM main.statement_metrics WHERE section = 'NOTE'"
        )
        conn.commit()
        log.info("Notes fallback snapshot saved: %s", archive_path)
    finally:
        conn.execute("DETACH DATABASE notes_archive")


def _restore_missing_notes(conn: sqlite3.Connection, archive_path: Path) -> int:
    """Restore only note periods absent from the latest VCI response."""
    if not archive_path.is_file():
        return 0
    conn.execute("ATTACH DATABASE ? AS notes_archive", (f"file:{archive_path}?mode=ro",))
    try:
        if not conn.execute(
            "SELECT 1 FROM notes_archive.sqlite_master WHERE type='table' AND name='note'"
        ).fetchone():
            return 0
        source_columns = _table_columns(conn, "notes_archive", "note")
        if not source_columns:
            return 0
        fields = [column for column in source_columns if column not in {""}]
        _ensure_wide_table(conn, "note", [
            column for column in fields
            if column not in {
                "ticker", "period_kind", "year_report", "quarter_report", "length_report",
                "public_date", "create_date", "update_date", "fetched_at",
            }
        ])
        target_columns = set(_table_columns(conn, "main", "note"))
        fields = [column for column in fields if column in target_columns]
        if not all(column in fields for column in NOTE_KEY_COLUMNS):
            return 0
        field_sql = ", ".join(_identifier(column) for column in fields)
        missing_where = " AND ".join(
            f"v.{_identifier(column)} = s.{_identifier(column)}" for column in NOTE_KEY_COLUMNS
        )
        before = conn.execute(
            f"SELECT COUNT(*) FROM notes_archive.note AS s WHERE NOT EXISTS "
            f"(SELECT 1 FROM main.note AS v WHERE {missing_where})"
        ).fetchone()[0]
        if before:
            conn.execute(
                f"INSERT INTO main.note ({field_sql}) SELECT {field_sql} FROM notes_archive.note AS s "
                f"WHERE NOT EXISTS (SELECT 1 FROM main.note AS v WHERE {missing_where})"
            )
            conn.execute(
                "INSERT OR IGNORE INTO statement_periods "
                "SELECT * FROM notes_archive.note_periods AS s "
                "WHERE NOT EXISTS (SELECT 1 FROM main.statement_periods AS v "
                "WHERE v.ticker=s.ticker AND v.section=s.section "
                "AND v.period_kind=s.period_kind AND v.year_report=s.year_report "
                "AND v.quarter_report=s.quarter_report)"
            )
            conn.execute("INSERT OR IGNORE INTO statement_metrics SELECT * FROM notes_archive.note_metrics")
            conn.commit()
        return int(before)
    finally:
        conn.execute("DETACH DATABASE notes_archive")


def _headers() -> dict[str, str]:
    return {
        "accept": "application/json",
        "accept-language": "en-US,en;q=0.9,vi;q=0.8",
        "cache-control": "no-cache",
        "pragma": "no-cache",
        "origin": "https://trading.vietcap.com.vn",
        "referer": "https://trading.vietcap.com.vn/",
        "user-agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/145.0.0.0 Safari/537.36"
        ),
        "sec-fetch-dest": "empty",
        "sec-fetch-mode": "cors",
        "sec-fetch-site": "same-site",
        "sec-ch-ua": '"Not:A-Brand";v="99", "Google Chrome";v="145", "Chromium";v="145"',
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": '"Windows"',
        # Often optional for these endpoints, but aligned with VCI patterns.
        "device-id": DEVICE_ID,
        "connection": "keep-alive",
    }


def _build_opener() -> requests.Session:
    return requests.Session()


_next_start = 0.0


def _reserve_request(timeout: float) -> float:
    """Space request starts across workers and retries, including queue time in the budget."""
    global _next_start
    with HTTP_LOCK:
        now = time.monotonic()
        wait = max(0.0, _next_start - now)
        if REQUEST_DEADLINE is not None and now + wait >= REQUEST_DEADLINE:
            raise TimeoutError("Financial ingestion time budget exhausted")
        if wait:
            time.sleep(wait)
        now = time.monotonic()
        _next_start = now + REQUEST_DELAY_S
        if REQUEST_DEADLINE is not None:
            timeout = min(timeout, REQUEST_DEADLINE - now)
            if timeout <= 0:
                raise TimeoutError("Financial ingestion time budget exhausted")
        return timeout


def _request_json(
    opener: requests.Session,
    url: str,
    *,
    timeout_s: int | None = None,
    retries: int | None = None,
    backoff_base_s: float = 0.8,
) -> dict[str, Any]:
    timeout_s = REQUEST_TIMEOUT_S if timeout_s is None else timeout_s
    retries = REQUEST_RETRIES if retries is None else retries
    headers = _headers()
    last_err: Exception | None = None
    for attempt in range(retries + 1):
        try:
            timeout = _reserve_request(timeout_s)
            with opener.get(url, headers=headers, timeout=timeout) as response:
                response.raise_for_status()
                body = response.json()
            if not isinstance(body, dict):
                raise ValueError(f"Unexpected response type from {url}: {type(body).__name__}")
            if body.get("successful") is False or body.get("status") not in (None, 200, "200"):
                raise ValueError(f"Unsuccessful financial response from {url}")
            return body
        except requests.HTTPError as e:
            last_err = e
            if e.response.status_code not in (429, 500, 502, 503, 504) or attempt >= retries:
                raise
        except (requests.RequestException, OSError, ValueError) as e:
            last_err = e
            if attempt >= retries:
                raise
        delay = backoff_base_s * (2**attempt) + random.random() * 0.2
        if REQUEST_DEADLINE is not None:
            delay = min(delay, max(0, REQUEST_DEADLINE - time.monotonic()))
        time.sleep(delay)
    if last_err:
        raise last_err
    raise RuntimeError(f"Unexpected request loop fallthrough for {url}")


def _include_symbol(item: dict[str, Any], universe: str, allowed_floors: set[str]) -> bool:
    floor = str(item.get("floor") or "").upper()
    is_index = bool(item.get("isIndex") or item.get("index"))
    com_type = str(item.get("comTypeCode") or "").upper()
    listed = floor in {"HOSE", "HNX", "UPCOM"} and floor in allowed_floors

    if universe == "all":
        return floor in allowed_floors
    if universe == "listed":
        return listed
    if universe == "listed-non-index":
        return listed and not is_index
    # universe == "equity" (default): only stock-like instruments, no index/fund.
    return listed and not is_index and com_type in {"CT", "NH", "CK", "BH"}


def _collect_symbols(
    opener: requests.Session,
    universe: str,
    allowed_floors: set[str],
) -> tuple[list[str], list[dict[str, Any]]]:
    body = _request_json(opener, SEARCH_BAR_URL)
    data = body.get("data")
    if not isinstance(data, list):
        raise RuntimeError("search-bar response missing data[]")
    symbols: list[str] = []
    kept_meta: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in data:
        if not isinstance(item, dict):
            continue
        if not _include_symbol(item, universe, allowed_floors):
            continue
        code = str(item.get("code") or "").strip().upper()
        if not code or code in seen:
            continue
        seen.add(code)
        symbols.append(code)
        kept_meta.append(item)
    return symbols, kept_meta


def _fetch_metrics(opener: requests.Session, symbol: str) -> dict[str, list[dict[str, Any]]]:
    symbol_q = urllib.parse.quote(symbol.upper(), safe="")
    url = f"{V1_COMPANY_BASE}/{symbol_q}/financial-statement/metrics"
    body = _request_json(opener, url)
    data = body.get("data")
    if not isinstance(data, dict):
        raise RuntimeError(f"metrics invalid for {symbol}")
    out: dict[str, list[dict[str, Any]]] = {}
    for section in SECTIONS:
        arr = data.get(section)
        out[section] = arr if isinstance(arr, list) else []
    return out


def _fetch_section(
    opener: requests.Session,
    symbol: str,
    section: str,
) -> dict[str, list[dict[str, Any]]]:
    symbol_q = urllib.parse.quote(symbol.upper(), safe="")
    url = f"{V1_COMPANY_BASE}/{symbol_q}/financial-statement?section={section}"
    body = _request_json(opener, url)
    data = body.get("data")
    if not isinstance(data, dict):
        raise ValueError(f"Invalid {section} response for {symbol}")
    years = data.get("years")
    quarters = data.get("quarters")
    if not isinstance(years, list) or not isinstance(quarters, list):
        raise ValueError(f"Invalid {section} periods for {symbol}")
    if any(not isinstance(row, dict) for row in years + quarters):
        raise ValueError(f"Invalid {section} rows for {symbol}")
    return {
        "years": years if isinstance(years, list) else [],
        "quarters": quarters if isinstance(quarters, list) else [],
    }


def _to_int(v: Any, default: int = 0) -> int:
    try:
        if v is None or v == "":
            return default
        return int(v)
    except (TypeError, ValueError):
        return default


def _to_float(v: Any) -> float | None:
    if v is None:
        return None
    try:
        import math

        f = float(v)
        if math.isnan(f) or math.isinf(f):
            return None
        return f
    except (TypeError, ValueError):
        return None


def _default_out_dir() -> Path:
    return (
        Path(__file__).resolve().parents[2]
        / "data"
        / "financial-statements"
        / "vci_financial_statement_data"
    )


def _default_db_path() -> Path:
    return Path(__file__).resolve().parents[2] / "data/sqlite/vci_financials.sqlite"


def _default_mapping_path(out_dir: Path) -> Path:
    return out_dir / "financial_statement_metrics.json"


def _default_symbols_path(out_dir: Path) -> Path:
    return out_dir / "symbols_search_bar.json"


def ensure_schema(conn: sqlite3.Connection) -> None:
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA temp_store=MEMORY;")
    ensure_provenance(conn)

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS statement_metrics (
          section        TEXT NOT NULL,
          field          TEXT NOT NULL,
          name           TEXT,
          title_vi       TEXT,
          title_en       TEXT,
          full_title_vi  TEXT,
          full_title_en  TEXT,
          level          INTEGER,
          parent         TEXT,
          fetched_at     TEXT NOT NULL,
          PRIMARY KEY (section, field)
        );
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_statement_metrics_name ON statement_metrics(name);")

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS statement_periods (
          ticker         TEXT NOT NULL,
          section        TEXT NOT NULL,
          period_kind    TEXT NOT NULL,  -- YEAR | QUARTER
          year_report    INTEGER NOT NULL,
          quarter_report INTEGER NOT NULL,
          length_report  INTEGER,
          public_date    TEXT,
          create_date    TEXT,
          update_date    TEXT,
          values_json    TEXT NOT NULL,
          fetched_at     TEXT NOT NULL,
          PRIMARY KEY (ticker, section, period_kind, year_report, quarter_report)
        );
        """
    )

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS statement_values (
          ticker         TEXT NOT NULL,
          section        TEXT NOT NULL,
          period_kind    TEXT NOT NULL,  -- YEAR | QUARTER
          year_report    INTEGER NOT NULL,
          quarter_report INTEGER NOT NULL,
          field          TEXT NOT NULL,
          value          REAL,
          fetched_at     TEXT NOT NULL,
          PRIMARY KEY (ticker, section, period_kind, year_report, quarter_report, field)
        );
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_statement_values_ticker ON statement_values(ticker);")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_statement_values_field ON statement_values(field);")

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS fetch_log (
          ticker     TEXT NOT NULL,
          status     TEXT NOT NULL,
          message    TEXT,
          fetched_at TEXT NOT NULL,
          PRIMARY KEY (ticker, fetched_at)
        );
        """
    )

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS meta (
          k TEXT PRIMARY KEY,
          v TEXT NOT NULL
        );
        """
    )
    conn.commit()


def upsert_metrics(
    conn: sqlite3.Connection,
    metrics: dict[str, list[dict[str, Any]]],
    fetched_at: str,
) -> dict[str, set[str]]:
    section_fields: dict[str, set[str]] = {s: set() for s in SECTIONS}
    for section, rows in metrics.items():
        if section not in section_fields:
            continue
        for row in rows:
            if not isinstance(row, dict):
                continue
            field = str(row.get("field") or "").strip().lower()
            if not field:
                continue
            section_fields[section].add(field)
            conn.execute(
                """
                INSERT OR REPLACE INTO statement_metrics(
                  section, field, name, title_vi, title_en, full_title_vi, full_title_en,
                  level, parent, fetched_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    section,
                    field,
                    str(row.get("name") or "").strip() or None,
                    str(row.get("titleVi") or "").strip() or None,
                    str(row.get("titleEn") or "").strip() or None,
                    str(row.get("fullTitleVi") or "").strip() or None,
                    str(row.get("fullTitleEn") or "").strip() or None,
                    _to_int(row.get("level"), 0) or None,
                    str(row.get("parent") or "").strip() or None,
                    fetched_at,
                ),
            )
    conn.commit()
    return section_fields


def _quarter_value(row: dict[str, Any], period_kind: str) -> int:
    if period_kind == "YEAR":
        return 0
    for key in ("quarterReport", "quarter", "lengthReport"):
        quarter = _to_int(row.get(key), 0)
        if 0 <= quarter <= 4 and quarter != 0:
            return quarter
    return 0


def upsert_symbol_statements(
    conn: sqlite3.Connection,
    symbol: str,
    section_payloads: dict[str, dict[str, list[dict[str, Any]]]],
    fields_by_section: dict[str, set[str]],
    fetched_at: str,
    *,
    store_values_json: bool,
    write_wide: bool = False,
    wide_columns: "dict[str, set[str]] | None" = None,
) -> tuple[int, int]:
    ticker = symbol.upper()
    period_rows = 0
    value_rows = 0

    # Phase 1 (direct-wide mode only): discover new field codes and extend table schemas.
    # DDL (ALTER TABLE) must happen outside the data transaction.
    if write_wide and wide_columns is not None:
        for section in SECTIONS:
            table = SECTION_TABLE_MAP[section]
            payload = section_payloads.get(section) or {"years": [], "quarters": []}
            wcols = wide_columns.setdefault(section, set())
            new_cols: set[str] = set()
            for rows_key in ("years", "quarters"):
                for row in (payload.get(rows_key) or []):
                    if not isinstance(row, dict):
                        continue
                    for k in row:
                        if isinstance(k, str) and FIELD_CODE_RE.fullmatch(k.lower()) and k.lower() not in wcols:
                            new_cols.add(k.lower())
            if new_cols:
                actual = {r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
                for f in new_cols:
                    if f not in actual:
                        conn.execute(f'ALTER TABLE {table} ADD COLUMN "{f}" REAL')
                    wcols.add(f)
                    fields_by_section.setdefault(section, set()).add(f)
                    conn.execute(
                        "INSERT OR IGNORE INTO statement_metrics(section, field, name, fetched_at) VALUES (?,?,?,?)",
                        (section, f, f.upper(), fetched_at),
                    )
        conn.commit()

    # Phase 2: write data (statement_periods + wide tables or statement_values)
    with conn:
        for section in SECTIONS:
            table = SECTION_TABLE_MAP[section]
            payload = section_payloads.get(section) or {"years": [], "quarters": []}
            for period_kind, rows_key in (("YEAR", "years"), ("QUARTER", "quarters")):
                rows = payload.get(rows_key)
                if not isinstance(rows, list):
                    continue
                for row in rows:
                    if not isinstance(row, dict):
                        continue
                    year_report = _to_int(row.get("yearReport") or row.get("year"), 0)
                    quarter_report = _quarter_value(row, period_kind)
                    if year_report <= 0:
                        continue

                    if period_kind == "QUARTER" and not 1 <= quarter_report <= 4:
                        continue
                    if write_wide and wide_columns is not None:
                        row_key_map = {k.lower(): k for k in row if isinstance(k, str)}
                        metadata = dict(
                            ticker=ticker, period_kind=period_kind,
                            year_report=year_report, quarter_report=quarter_report,
                            length_report=_to_int(row.get("lengthReport"), 0) or None,
                            public_date=str(row.get("publicDate") or "").strip() or None,
                            create_date=str(row.get("createDate") or "").strip() or None,
                            update_date=str(row.get("updateDate") or "").strip() or None,
                            fetched_at=fetched_at,
                        )
                        changed = write_statement(
                            conn, section, metadata,
                            {f: row.get(row_key_map.get(f)) for f in wide_columns.get(section, set())},
                            "VCI", json.dumps(row, ensure_ascii=False) if store_values_json else "{}",
                        )
                        period_rows += int(changed)
                        value_rows += int(changed)
                        continue

                    conn.execute(
                        """
                        INSERT OR REPLACE INTO statement_periods(
                          ticker, section, period_kind, year_report, quarter_report, length_report,
                          public_date, create_date, update_date, values_json, fetched_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            ticker,
                            section,
                            period_kind,
                            year_report,
                            quarter_report,
                            _to_int(row.get("lengthReport"), 0) or None,
                            str(row.get("publicDate") or "").strip() or None,
                            str(row.get("createDate") or "").strip() or None,
                            str(row.get("updateDate") or "").strip() or None,
                            (
                                json.dumps(row, ensure_ascii=False, separators=(",", ":"))
                                if store_values_json
                                else "{}"
                            ),
                            fetched_at,
                        ),
                    )
                    period_rows += 1

                    row_key_map: dict[str, str] = {
                        k.lower(): k for k in row.keys() if isinstance(k, str)
                    }

                    # Legacy path: write to statement_values (used for --no-wide-convert or --convert-only)
                    dynamic_fields = {
                        key for key in row_key_map.keys() if FIELD_CODE_RE.fullmatch(key)
                    }
                    fields = fields_by_section.setdefault(section, set())
                    missing_fields = dynamic_fields - fields
                    for mf in missing_fields:
                        conn.execute(
                            """
                            INSERT OR IGNORE INTO statement_metrics(
                              section, field, name, fetched_at
                            ) VALUES (?, ?, ?, ?)
                            """,
                            (section, mf, mf.upper(), fetched_at),
                        )
                    fields.update(dynamic_fields)

                    for field in fields:
                        raw_key = row_key_map.get(field)
                        if not raw_key:
                            continue
                        number = _to_float(row.get(raw_key))
                        conn.execute(
                            """
                            INSERT OR REPLACE INTO statement_values(
                              ticker, section, period_kind, year_report, quarter_report, field, value, fetched_at
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                ticker,
                                section,
                                period_kind,
                                year_report,
                                quarter_report,
                                field,
                                number,
                                fetched_at,
                            ),
                        )
                        value_rows += 1
    return period_rows, value_rows


def _fetch_symbol_all_sections(
    symbol: str,
) -> dict[str, dict[str, list[dict[str, Any]]]]:
    # Pool connections across all four sections without sharing cookies across threads.
    with _build_opener() as opener:
        return {section: _fetch_section(opener, symbol, section) for section in SECTIONS}


def _norm_floor_set(floor_arg: str) -> set[str]:
    if not floor_arg.strip():
        return {"HOSE", "HNX", "UPCOM", "OTC", "OTHER", "STOP"}
    parts = {p.strip().upper() for p in floor_arg.split(",") if p.strip()}
    if "ALL" in parts:
        return {"HOSE", "HNX", "UPCOM", "OTC", "OTHER", "STOP"}
    valid = {"HOSE", "HNX", "UPCOM", "OTC", "OTHER", "STOP"}
    keep = parts & valid
    if not keep:
        raise ValueError(f"Invalid --floors={floor_arg}. Valid: {', '.join(sorted(valid))},ALL")
    return keep


def _trim_period_rows(
    rows: list[dict[str, Any]],
    period_kind: str,
    max_years: int,
    max_quarters: int,
) -> list[dict[str, Any]]:
    if not rows:
        return []

    if period_kind == "YEAR":
        cap = max_years if max_years > 0 else len(rows)
        sorted_rows = sorted(rows, key=lambda r: _to_int(r.get("yearReport") or r.get("year"), 0), reverse=True)
        return sorted_rows[:cap]

    cap = max_quarters if max_quarters > 0 else len(rows)

    def _yq(r: dict[str, Any]) -> tuple[int, int]:
        y = _to_int(r.get("yearReport") or r.get("year"), 0)
        q = _to_int(r.get("quarterReport") or r.get("quarter") or r.get("lengthReport"), 0)
        return (y, q)

    sorted_rows = sorted(rows, key=_yq, reverse=True)
    return sorted_rows[:cap]


def _ensure_wide_table(conn: sqlite3.Connection, table: str, fields: list[str]) -> None:
    """Create wide-format table if it doesn't exist, then add any new field columns."""
    col_defs = ",\n  ".join(f'"{f}" REAL' for f in fields)
    conn.execute(
        f"""
        CREATE TABLE IF NOT EXISTS {table} (
          ticker         TEXT NOT NULL,
          period_kind    TEXT NOT NULL,
          year_report    INTEGER NOT NULL,
          quarter_report INTEGER NOT NULL,
          length_report  INTEGER,
          public_date    TEXT,
          create_date    TEXT,
          update_date    TEXT,
          fetched_at     TEXT NOT NULL,
          {col_defs + ',' if col_defs else ''}
          PRIMARY KEY (ticker, period_kind, year_report, quarter_report)
        )
        """
    )
    existing = {row[1] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    for f in fields:
        if f not in existing:
            conn.execute(f'ALTER TABLE {table} ADD COLUMN "{f}" REAL')
    conn.commit()


def convert_normalized_to_wide(conn: sqlite3.Connection) -> None:
    """Pivot statement_periods + statement_values into wide-format per-section tables.

    Wide-format tables (balance_sheet, income_statement, cash_flow, note) have one row
    per (ticker, period_kind, year_report, quarter_report) with each field code as its
    own column — matching the original vci_financials.sqlite schema consumed by the backend.
    """
    log.info("Converting normalized data → wide format …")
    for section, table in SECTION_TABLE_MAP.items():
        # All known field codes for this section
        fields: list[str] = [
            row[0]
            for row in conn.execute(
                "SELECT field FROM statement_metrics WHERE section=? ORDER BY field",
                (section,),
            ).fetchall()
        ]
        if not fields:
            log.info("  [%s] no fields in statement_metrics — skipping", table)
            continue

        _ensure_wide_table(conn, table, fields)

        # Period metadata rows
        periods = conn.execute(
            """
            SELECT ticker, period_kind, year_report, quarter_report,
                   length_report, public_date, create_date, update_date, fetched_at
            FROM statement_periods
            WHERE section = ?
            """,
            (section,),
        ).fetchall()

        if not periods:
            log.info("  [%s] no periods — skipping", table)
            continue

        log.info("  [%s] loading values for %d periods …", table, len(periods))

        # Process in ticker batches to avoid loading millions of rows into RAM at once
        TICKER_BATCH = 200
        tickers_in_section = list({row[0] for row in periods})
        upserted = 0
        for i in range(0, len(tickers_in_section), TICKER_BATCH):
            ticker_batch = tickers_in_section[i : i + TICKER_BATCH]
            placeholders = ",".join("?" for _ in ticker_batch)
            val_map: dict[tuple[str, str, int, int], dict[str, Any]] = {}
            for row in conn.execute(
                f"SELECT ticker, period_kind, year_report, quarter_report, field, value "
                f"FROM statement_values WHERE section = ? AND ticker IN ({placeholders})",
                [section, *ticker_batch],
            ):
                key = (row[0], row[1], row[2], row[3])
                if key not in val_map:
                    val_map[key] = {}
                val_map[key][row[4]] = row[5]

            batch = []
            for ticker, pk, year, quarter, length, pub, cre, upd, fat in periods:
                if ticker not in ticker_batch:
                    continue
                fvs = val_map.get((ticker, pk, year, quarter), {})
                if any(value is not None for value in fvs.values()):
                    batch.append([ticker, pk, year, quarter, length, pub, cre, upd, fat, *[fvs.get(f) for f in fields]])

            if batch:
                for values in batch:
                    metadata = dict(zip(
                        ("ticker", "period_kind", "year_report", "quarter_report", "length_report",
                         "public_date", "create_date", "update_date", "fetched_at"), values[:9]))
                    write_statement(conn, section, metadata, dict(zip(fields, values[9:])), "VCI")
                conn.commit()
                upserted += len(batch)

        log.info("  [%s] upserted %d wide rows", table, upserted)

    log.info("Wide-format conversion done.")


def cleanup_normalized_values(conn: sqlite3.Connection) -> None:
    """Drop heavy normalized rows after wide tables are refreshed.

    statement_values is only an intermediate source for wide-table conversion and
    dominates database size. Clearing it keeps runtime tables intact while cutting
    disk footprint dramatically.
    """
    deleted: int | None
    try:
        deleted = conn.execute("DELETE FROM statement_values").rowcount
        conn.commit()
    except sqlite3.OperationalError as exc:
        # Large DELETE in WAL mode can temporarily need extra disk for journal pages.
        # If disk is tight, fall back to table reset (drop + recreate) to avoid rerunning
        # the whole fetch job after wide tables are already built.
        if "database or disk is full" not in str(exc).lower():
            raise
        conn.rollback()
        log.warning("DELETE statement_values failed due to low disk; recreating table instead")
        conn.execute("DROP TABLE IF EXISTS statement_values")
        conn.execute(
            """
            CREATE TABLE statement_values (
              ticker         TEXT NOT NULL,
              section        TEXT NOT NULL,
              period_kind    TEXT NOT NULL,  -- YEAR | QUARTER
              year_report    INTEGER NOT NULL,
              quarter_report INTEGER NOT NULL,
              field          TEXT NOT NULL,
              value          REAL,
              fetched_at     TEXT NOT NULL,
              PRIMARY KEY (ticker, section, period_kind, year_report, quarter_report, field)
            );
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_statement_values_ticker ON statement_values(ticker);")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_statement_values_field ON statement_values(field);")
        conn.commit()
        deleted = None
    try:
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    except Exception:
        pass
    try:
        conn.execute("VACUUM")
        log.info("VACUUM complete — disk space reclaimed")
    except Exception as exc:
        log.warning("VACUUM failed: %s", exc)
    if deleted is None:
        log.info("Normalized cleanup done: statement_values table recreated")
    else:
        log.info("Normalized cleanup done: deleted %d rows from statement_values", deleted)


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Fetch VCI financial statement + metrics into SQLite and mapping JSON."
    )
    parser.add_argument("--symbols", default="", help="Comma-separated symbols to fetch. Empty = use search-bar list.")
    parser.add_argument("--limit", type=int, default=0, help="Limit number of symbols after discovery.")
    parser.add_argument("--workers", type=int, default=10, help="Parallel workers for fetching symbols.")
    parser.add_argument(
        "--batch-size",
        type=int,
        default=50,
        help="How many symbols to fetch per batch. Lower = lower RAM/IO spike.",
    )
    parser.add_argument(
        "--universe",
        choices=["all", "listed", "listed-non-index", "equity"],
        default="equity",
        help="Symbol universe when --symbols is empty. Default: equity (listed stocks only).",
    )
    parser.add_argument(
        "--floors",
        default="HOSE,HNX,UPCOM",
        help="Comma-separated floor filter (e.g. HOSE or HOSE,HNX,UPCOM or ALL).",
    )
    parser.add_argument(
        "--max-years",
        type=int,
        default=0,
        help="Keep latest N yearly periods per symbol/section. 0 = keep all (default).",
    )
    parser.add_argument(
        "--max-quarters",
        type=int,
        default=0,
        help="Keep latest N quarterly periods per symbol/section. 0 = keep all (default).",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=0.0,
        help="Minimum delay between HTTP request starts. Useful for throttling.",
    )
    parser.add_argument(
        "--store-values-json",
        action="store_true",
        help="Store full raw period JSON in statement_periods.values_json (bigger DB). Default: off.",
    )
    parser.add_argument(
        "--resume-missing",
        action="store_true",
        help="When enabled, skip symbols already marked ok; retry previously failed symbols.",
    )
    parser.add_argument("--check-pending", action="store_true",
                        help="Read-only check for safe-run. Exit 3 if no symbols need refreshing.")
    parser.add_argument("--resume-since-hours", type=float, default=0,
                        help="With --resume-missing, refresh successes older than N hours; 0 skips all successes.")
    parser.add_argument("--max-runtime", type=float, default=1800, help="Fetch time budget in seconds; post-fetch SQLite maintenance is excluded")
    parser.add_argument("--max-consecutive-errors", type=int, default=10, help="Stop after this many consecutive failed symbols")
    parser.add_argument("--retry", type=int, default=3, help="HTTP retries per request.")
    parser.add_argument("--timeout", type=int, default=20, help="HTTP timeout seconds.")
    parser.add_argument("--mapping-symbol", default="FPT", help="Symbol used to fetch metrics mapping.")
    parser.add_argument(
        "--mapping-symbols",
        default="",
        help="Comma-separated symbols to merge metrics mapping from (e.g. FPT,TCB).",
    )
    parser.add_argument(
        "--out-dir",
        default="",
        help="Output folder. Default: <repo>/data/financial-statements/vci_financial_statement_data",
    )
    parser.add_argument("--db-path", default="", help="SQLite DB path. Default: data/sqlite/vci_financials.sqlite")
    parser.add_argument("--ssi-fallback-db", default="",
                        help="SSI archive to merge after fetching; defaults to the local SSI archive for the canonical runtime DB.")
    parser.add_argument(
        "--notes-fallback-db",
        default="",
        help="Durable VCI-only notes fallback SQLite path. Default: next to --db-path.",
    )
    parser.add_argument(
        "--mapping-file",
        default="",
        help="Mapping JSON path. Default: <out-dir>/financial_statement_metrics.json",
    )
    parser.add_argument(
        "--symbols-file",
        default="",
        help="Symbols snapshot JSON path. Default: <out-dir>/symbols_search_bar.json",
    )
    parser.add_argument("--test-only", action="store_true", help="Fetch only mapping symbol(s) (ignores list).")
    parser.add_argument(
        "--no-wide-convert",
        action="store_true",
        help="Skip converting normalized data to wide-format tables after fetch.",
    )
    parser.add_argument(
        "--convert-only",
        action="store_true",
        help="Skip fetching — only run wide-format conversion from existing normalized data.",
    )
    parser.add_argument(
        "--keep-normalized-values",
        action="store_true",
        help="Keep heavy statement_values rows after wide conversion. Default: cleanup to save disk.",
    )
    return parser.parse_args()


def _latest_successful_symbols(conn: sqlite3.Connection, since: str = "") -> set[str]:
    rows = conn.execute("""
        SELECT log.ticker FROM fetch_log log
        JOIN (SELECT ticker, MAX(fetched_at) AS fetched_at FROM fetch_log GROUP BY ticker) latest
          ON latest.ticker = log.ticker AND latest.fetched_at = log.fetched_at
        WHERE log.status = 'ok' AND log.fetched_at >= ?
    """, (since,))
    return {row[0] for row in rows}


def main() -> int:
    args = _parse_args()
    global REQUEST_DELAY_S, REQUEST_RETRIES, REQUEST_TIMEOUT_S, REQUEST_DEADLINE
    if args.resume_since_hours < 0 or (args.resume_since_hours and not args.resume_missing):
        raise ValueError("--resume-since-hours requires --resume-missing and a nonnegative age")
    if args.max_runtime <= 0 or args.max_consecutive_errors < 1:
        raise ValueError("Runtime and consecutive-error limits must be positive")
    REQUEST_DEADLINE = time.monotonic() + args.max_runtime
    if not 0 <= args.retry <= 5:
        raise ValueError("--retry must be 0..5")
    if args.timeout <= 0:
        raise ValueError("--timeout must be positive")
    REQUEST_TIMEOUT_S = args.timeout
    REQUEST_RETRIES = args.retry
    REQUEST_DELAY_S = max(0.0, float(args.delay))
    with _build_opener() as opener:
        return _run(args, opener)


def _run(args: argparse.Namespace, opener: requests.Session) -> int:
    global REQUEST_DEADLINE
    out_dir = Path(args.out_dir).resolve() if args.out_dir else _default_out_dir()
    db_path = Path(args.db_path).resolve() if args.db_path else _default_db_path()
    notes_fallback_path = (
        Path(args.notes_fallback_db).resolve()
        if args.notes_fallback_db
        else db_path.with_name(f"{db_path.stem}_notes_fallback.sqlite")
    )
    mapping_path = Path(args.mapping_file).resolve() if args.mapping_file else _default_mapping_path(out_dir)
    symbols_path = Path(args.symbols_file).resolve() if args.symbols_file else _default_symbols_path(out_dir)

    if args.check_pending:
        if not args.resume_missing or args.convert_only:
            raise ValueError("--check-pending requires --resume-missing and a fetch run")
        if not db_path.is_file():
            return 0
        conn = sqlite3.connect(f"{db_path.as_uri()}?mode=ro", uri=True)
    else:
        out_dir.mkdir(parents=True, exist_ok=True)
        db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(db_path))
    if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='meta'").fetchone():
        if conn.execute("SELECT v FROM meta WHERE k='data_source'").fetchone() == ("SSI JSONL",):
            conn.close()
            raise ValueError("Refusing to fetch Vietcap into the separate SSI archive")
    if not args.check_pending:
        ensure_schema(conn)
    fetched_at = dt.datetime.now(dt.timezone.utc).isoformat()

    # --convert-only: skip all fetching, just rebuild wide tables from existing data
    if args.convert_only:
        _archive_notes(conn, notes_fallback_path)
        convert_normalized_to_wide(conn)
        if not args.keep_normalized_values:
            cleanup_normalized_values(conn)
        conn.close()
        return 0

    mapping_symbols = [
        s.strip().upper()
        for s in (args.mapping_symbols or args.mapping_symbol or "FPT").split(",")
        if s.strip()
    ]
    floors = _norm_floor_set(args.floors)

    if args.test_only:
        symbols = mapping_symbols
        symbol_meta = [{"code": s} for s in mapping_symbols]
    elif args.symbols.strip():
        symbols = sorted({s.strip().upper() for s in args.symbols.split(",") if s.strip()})
        symbol_meta: list[dict[str, Any]] = [{"code": s} for s in symbols]
    else:
        symbols, symbol_meta = _collect_symbols(opener, args.universe, floors)

    if args.limit and args.limit > 0:
        symbols = symbols[: args.limit]

    if not symbols:
        raise ValueError("Empty financial symbol universe")
    if args.resume_missing:
        # A newer error must be retried even if an older run succeeded.
        since = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=args.resume_since_hours)).isoformat() if args.resume_since_hours else ""
        done = _latest_successful_symbols(conn, since)
        symbols = [s for s in symbols if s not in done]

    if args.check_pending or not symbols:
        conn.close()
        REQUEST_DEADLINE = None
        if not symbols:
            log.info("No symbols to fetch.")
            return 3 if args.check_pending else 0
        return 0

    _archive_notes(conn, notes_fallback_path)
    merged_metrics: dict[str, dict[str, dict[str, Any]]] = {s: {} for s in SECTIONS}
    for sym in mapping_symbols:
        m = _fetch_metrics(opener, sym)
        for section, rows in m.items():
            if section not in merged_metrics:
                continue
            for row in rows:
                if not isinstance(row, dict):
                    continue
                field = str(row.get("field") or "").strip().lower()
                if not field:
                    continue
                merged_metrics[section][field] = row
    metrics = {section: list(fields.values()) for section, fields in merged_metrics.items()}

    fields_by_section = upsert_metrics(conn, metrics, fetched_at)
    mapping_path.write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    log.info("Mapping saved: %s", mapping_path)

    # Pre-create wide tables and enable direct-write mode (avoids building statement_values
    # as a multi-GB intermediate table that causes disk exhaustion on full runs).
    wide_columns: dict[str, set[str]] | None = None
    if not args.no_wide_convert:
        wide_columns = {}
        for section in SECTIONS:
            table = SECTION_TABLE_MAP[section]
            fields_list = list(fields_by_section.get(section, set()))
            _ensure_wide_table(conn, table, fields_list)
            wide_columns[section] = set(fields_list)
        log.info(
            "Wide tables pre-created — direct-write mode ON (no statement_values intermediate). "
            "Fields per section: %s",
            {s: len(f) for s, f in wide_columns.items()},
        )

    symbols_path.write_text(
        json.dumps(
            {
                "fetched_at": fetched_at,
                "universe": args.universe,
                "floors": sorted(floors),
                "count": len(symbols),
                "symbols": symbols,
                "raw_count": len(symbol_meta),
                "raw_data": symbol_meta,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    log.info("Symbols snapshot saved: %s (count=%d)", symbols_path, len(symbols))

    conn.executemany("INSERT OR REPLACE INTO meta(k,v) VALUES (?,?)", [
        ('last_run_started', fetched_at), ('last_run_status', 'running'),
        ('last_run_scope', 'subset' if args.symbols.strip() or args.limit or args.test_only or args.resume_missing else 'full'),
        ('last_run_total', str(len(symbols)))])
    conn.commit()
    success = 0
    failed = 0
    total_period_rows = 0
    total_value_rows = 0
    started = time.time()

    max_workers = max(1, min(int(args.workers), 32))
    log.info("Fetching %d symbols with %d workers", len(symbols), max_workers)

    batch_size = max(1, int(args.batch_size))
    processed = 0
    consecutive_errors = 0
    stop_reason = ''
    for bstart in range(0, len(symbols), batch_size):
        if time.monotonic() >= REQUEST_DEADLINE:
            stop_reason = 'time_budget'
            break
        batch = symbols[bstart : bstart + batch_size]
        with ThreadPoolExecutor(max_workers=max_workers) as error:
            fut_map = {error.submit(_fetch_symbol_all_sections, sym): sym for sym in batch}
            for fut in as_completed(fut_map):
                if time.monotonic() >= REQUEST_DEADLINE:
                    stop_reason = 'time_budget'
                    for pending in fut_map:
                        pending.cancel()
                    break
                symbol = fut_map[fut]
                try:
                    raw_payloads = fut.result()
                    trimmed_payloads: dict[str, dict[str, list[dict[str, Any]]]] = {}
                    for section in SECTIONS:
                        sec_payload = raw_payloads.get(section) or {"years": [], "quarters": []}
                        years = _trim_period_rows(
                            sec_payload.get("years") if isinstance(sec_payload.get("years"), list) else [],
                            "YEAR",
                            args.max_years,
                            args.max_quarters,
                        )
                        quarters = _trim_period_rows(
                            sec_payload.get("quarters") if isinstance(sec_payload.get("quarters"), list) else [],
                            "QUARTER",
                            args.max_years,
                            args.max_quarters,
                        )
                        if not args.store_values_json:
                            for row in years:
                                row.pop("values_json", None)
                            for row in quarters:
                                row.pop("values_json", None)
                        trimmed_payloads[section] = {"years": years, "quarters": quarters}

                    p_rows, v_rows = upsert_symbol_statements(
                        conn,
                        symbol,
                        section_payloads=trimmed_payloads,
                        fields_by_section=fields_by_section,
                        fetched_at=fetched_at,
                        store_values_json=args.store_values_json,
                        write_wide=(wide_columns is not None),
                        wide_columns=wide_columns,
                    )
                    conn.execute(
                        "INSERT OR REPLACE INTO fetch_log(ticker, status, message, fetched_at) VALUES (?, ?, ?, ?)",
                        (symbol, "ok", f"period_rows={p_rows}, value_rows={v_rows}", fetched_at),
                    )
                    total_period_rows += p_rows
                    total_value_rows += v_rows
                    success += 1
                    consecutive_errors = 0
                except Exception as e:
                    failed += 1
                    consecutive_errors += 1
                    conn.execute(
                        "INSERT OR REPLACE INTO fetch_log(ticker, status, message, fetched_at) VALUES (?, ?, ?, ?)",
                        (symbol, "error", str(e)[:800], fetched_at),
                    )
                    log.warning("Failed %s: %s", symbol, e)
                processed += 1
                if consecutive_errors >= args.max_consecutive_errors:
                    stop_reason = 'consecutive_errors'
                    REQUEST_DEADLINE = time.monotonic()
                    for pending in fut_map:
                        pending.cancel()
                    break
                if processed % 50 == 0 or processed == len(symbols):
                    log.info("Progress %d/%d | ok=%d failed=%d", processed, len(symbols), success, failed)
        conn.commit()
        if stop_reason:
            break
    conn.commit()

    elapsed = time.time() - started
    conn.execute("INSERT OR REPLACE INTO meta(k, v) VALUES(?, ?)", ("last_run_at", fetched_at))
    conn.execute("INSERT OR REPLACE INTO meta(k, v) VALUES(?, ?)", ("last_run_success", str(success)))
    conn.execute("INSERT OR REPLACE INTO meta(k, v) VALUES(?, ?)", ("last_run_failed", str(failed)))
    conn.execute("INSERT OR REPLACE INTO meta(k, v) VALUES(?, ?)", ("last_run_seconds", f"{elapsed:.2f}"))
    conn.commit()

    if not args.no_wide_convert:
        if wide_columns is None:
            # Fallback: post-hoc conversion when direct-write was disabled
            convert_normalized_to_wide(conn)
        # statement_values is empty in direct-write mode; cleanup is a cheap no-op but still
        # runs VACUUM to compact the WAL and reclaim any fragmented pages.
        if not args.keep_normalized_values:
            cleanup_normalized_values(conn)

    restored_notes = _restore_missing_notes(conn, notes_fallback_path)
    if restored_notes:
        log.warning("Restored %d missing VCI-only note periods from %s", restored_notes, notes_fallback_path)

    if not args.no_wide_convert:
        from scripts.financials.merge_ssi import DEFAULT_SSI_DB, merge_ssi
        fallback = Path(args.ssi_fallback_db).resolve() if args.ssi_fallback_db else DEFAULT_SSI_DB
        if args.ssi_fallback_db or (db_path == _default_db_path() and fallback.is_file()):
            if fallback.resolve() == db_path.resolve():
                raise ValueError("SSI fallback and Vietcap target must be different databases")
            log.info("SSI fallback inserts/updates: %s", merge_ssi(conn, fallback))

    try:
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    except Exception:
        pass
    conn.executemany("INSERT OR REPLACE INTO meta(k,v) VALUES (?,?)", [
        ('last_run_finished', dt.datetime.now(dt.timezone.utc).isoformat()),
        ('last_run_status', 'partial' if failed or stop_reason else 'ok'),
        ('last_run_reason', stop_reason), ('last_run_unprocessed', str(len(symbols) - processed))])
    conn.commit()
    conn.close()

    log.info(
        "Done. symbols=%d ok=%d failed=%d period_rows=%d value_rows=%d elapsed=%.1fs db=%s",
        len(symbols),
        success,
        failed,
        total_period_rows,
        total_value_rows,
        elapsed,
        db_path,
    )
    log.info("Unprocessed: %d; stop reason: %s", len(symbols) - processed, stop_reason or "complete")
    REQUEST_DEADLINE = None
    return 75 if failed or stop_reason else 0


if __name__ == "__main__":
    raise SystemExit(main())
