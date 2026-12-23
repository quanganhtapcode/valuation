#!/usr/bin/env python3
"""Fetch VCI financial statements + metrics into SQLite.

Data sources:
  - GET /v2/company/search-bar?language=1           (symbol universe)
  - GET /v1/company/{SYMBOL}/financial-statement/metrics
  - GET /v1/company/{SYMBOL}/financial-statement?section=...

Outputs:
  - SQLite DB with statement periods, statement values, and mapping metrics
  - JSON file containing raw mapping payload from metrics endpoint
  - JSON file containing symbol universe snapshot used for the run"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any
import requests

if not __package__:
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.fetch import vci_financials_api as api
from scripts.fetch.vci_financials_api import (
    SECTIONS,
    build_opener,
    collect_symbols,
    fetch_metrics,
    fetch_symbol_all_sections,
)
from scripts.fetch.vci_financials_db import (
    SECTION_TABLE_MAP,
    archive_notes,
    cleanup_normalized_values,
    convert_normalized_to_wide,
    ensure_schema,
    ensure_wide_table,
    norm_floor_set,
    restore_missing_notes,
    trim_period_rows,
    upsert_metrics,
    upsert_symbol_statements,
)


log = logging.getLogger(__name__)


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)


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
    if args.resume_since_hours < 0 or (args.resume_since_hours and not args.resume_missing):
        raise ValueError("--resume-since-hours requires --resume-missing and a nonnegative age")
    if args.max_runtime <= 0 or args.max_consecutive_errors < 1:
        raise ValueError("Runtime and consecutive-error limits must be positive")
    api.REQUEST_DEADLINE = time.monotonic() + args.max_runtime
    if not 0 <= args.retry <= 5:
        raise ValueError("--retry must be 0..5")
    if args.timeout <= 0:
        raise ValueError("--timeout must be positive")
    api.REQUEST_TIMEOUT_S = args.timeout
    api.REQUEST_RETRIES = args.retry
    api.REQUEST_DELAY_S = max(0.0, float(args.delay))
    with build_opener() as opener:
        return _run(args, opener)


def _run(args: argparse.Namespace, opener: requests.Session) -> int:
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
        archive_notes(conn, notes_fallback_path)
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
    floors = norm_floor_set(args.floors)

    if args.test_only:
        symbols = mapping_symbols
        symbol_meta = [{"code": s} for s in mapping_symbols]
    elif args.symbols.strip():
        symbols = sorted({s.strip().upper() for s in args.symbols.split(",") if s.strip()})
        symbol_meta: list[dict[str, Any]] = [{"code": s} for s in symbols]
    else:
        symbols, symbol_meta = collect_symbols(opener, args.universe, floors)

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
        api.REQUEST_DEADLINE = None
        if not symbols:
            log.info("No symbols to fetch.")
            return 3 if args.check_pending else 0
        return 0

    archive_notes(conn, notes_fallback_path)
    merged_metrics: dict[str, dict[str, dict[str, Any]]] = {s: {} for s in SECTIONS}
    for sym in mapping_symbols:
        m = fetch_metrics(opener, sym)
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
            ensure_wide_table(conn, table, fields_list)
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
        ('last_run_scope', 'subset' if args.symbols.strip() or args.limit or args.test_only else 'resume' if args.resume_missing else 'full'),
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
        if time.monotonic() >= api.REQUEST_DEADLINE:
            stop_reason = 'time_budget'
            break
        batch = symbols[bstart : bstart + batch_size]
        with ThreadPoolExecutor(max_workers=max_workers) as error:
            fut_map = {error.submit(fetch_symbol_all_sections, sym): sym for sym in batch}
            for fut in as_completed(fut_map):
                if time.monotonic() >= api.REQUEST_DEADLINE:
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
                        years = trim_period_rows(
                            sec_payload.get("years") if isinstance(sec_payload.get("years"), list) else [],
                            "YEAR",
                            args.max_years,
                            args.max_quarters,
                        )
                        quarters = trim_period_rows(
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
                    api.REQUEST_DEADLINE = time.monotonic()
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

    restored_notes = restore_missing_notes(conn, notes_fallback_path)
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
    api.REQUEST_DEADLINE = None
    return 75 if failed or stop_reason else 0


if __name__ == "__main__":
    raise SystemExit(main())
