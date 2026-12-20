"""SQLite schema and writers for VCI financial statements."""

from __future__ import annotations

import logging
import json
import re
import sqlite3
from pathlib import Path
from typing import Any
from scripts.financials.storage import ensure_provenance, write_statement
from scripts.fetch.vci_financials_api import SECTIONS

log = logging.getLogger(__name__)


FIELD_CODE_RE = re.compile(r"^[a-z]{3}\d+$", re.IGNORECASE)



# Wide-format table names per section (mirrors vci_financials.sqlite schema)
SECTION_TABLE_MAP: dict[str, str] = {
    "BALANCE_SHEET": "balance_sheet",
    "INCOME_STATEMENT": "income_statement",
    "CASH_FLOW": "cash_flow",
    "NOTE": "note",
}



NOTE_KEY_COLUMNS = ("ticker", "period_kind", "year_report", "quarter_report")




def identifier(name: str) -> str:
    """Quote a SQLite identifier originating from a trusted schema lookup."""
    return f'"{name.replace(chr(34), chr(34) * 2)}"'




def table_columns(conn: sqlite3.Connection, schema: str, table: str) -> list[str]:
    return [row[1] for row in conn.execute(f"PRAGMA {schema}.table_info({identifier(table)})")]




def archive_notes(conn: sqlite3.Connection, archive_path: Path) -> None:
    """Keep a durable snapshot of VCI-only notes before the next fetch.

    SSI has no note rows, so it cannot be the fallback source for this section.
    The archive is intentionally separate from the main DB: it also survives a
    full rebuild of ``vci_financials.sqlite``.
    """
    if not conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='note'"
    ).fetchone():
        return
    note_columns = table_columns(conn, "main", "note")
    if not note_columns or not conn.execute("SELECT 1 FROM note LIMIT 1").fetchone():
        return

    archive_path.parent.mkdir(parents=True, exist_ok=True)
    conn.execute("ATTACH DATABASE ? AS notes_archive", (str(archive_path),))
    try:
        conn.execute("CREATE TABLE IF NOT EXISTS notes_archive.note AS SELECT * FROM main.note WHERE 0")
        archive_columns = set(table_columns(conn, "notes_archive", "note"))
        for column in note_columns:
            if column not in archive_columns:
                conn.execute(f"ALTER TABLE notes_archive.note ADD COLUMN {identifier(column)}")
        fields = ", ".join(identifier(column) for column in note_columns)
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




def restore_missing_notes(conn: sqlite3.Connection, archive_path: Path) -> int:
    """Restore only note periods absent from the latest VCI response."""
    if not archive_path.is_file():
        return 0
    conn.execute("ATTACH DATABASE ? AS notes_archive", (f"file:{archive_path}?mode=ro",))
    try:
        if not conn.execute(
            "SELECT 1 FROM notes_archive.sqlite_master WHERE type='table' AND name='note'"
        ).fetchone():
            return 0
        source_columns = table_columns(conn, "notes_archive", "note")
        if not source_columns:
            return 0
        fields = [column for column in source_columns if column not in {""}]
        ensure_wide_table(conn, "note", [
            column for column in fields
            if column not in {
                "ticker", "period_kind", "year_report", "quarter_report", "length_report",
                "public_date", "create_date", "update_date", "fetched_at",
            }
        ])
        target_columns = set(table_columns(conn, "main", "note"))
        fields = [column for column in fields if column in target_columns]
        if not all(column in fields for column in NOTE_KEY_COLUMNS):
            return 0
        field_sql = ", ".join(identifier(column) for column in fields)
        missing_where = " AND ".join(
            f"v.{identifier(column)} = s.{identifier(column)}" for column in NOTE_KEY_COLUMNS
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




def to_int(v: Any, default: int = 0) -> int:
    try:
        if v is None or v == "":
            return default
        return int(v)
    except (TypeError, ValueError):
        return default




def to_float(v: Any) -> float | None:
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
                    to_int(row.get("level"), 0) or None,
                    str(row.get("parent") or "").strip() or None,
                    fetched_at,
                ),
            )
    conn.commit()
    return section_fields




def quarter_value(row: dict[str, Any], period_kind: str) -> int:
    if period_kind == "YEAR":
        return 0
    for key in ("quarterReport", "quarter", "lengthReport"):
        quarter = to_int(row.get(key), 0)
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
                    year_report = to_int(row.get("yearReport") or row.get("year"), 0)
                    quarter_report = quarter_value(row, period_kind)
                    if year_report <= 0:
                        continue

                    if period_kind == "QUARTER" and not 1 <= quarter_report <= 4:
                        continue
                    if write_wide and wide_columns is not None:
                        row_key_map = {k.lower(): k for k in row if isinstance(k, str)}
                        metadata = dict(
                            ticker=ticker, period_kind=period_kind,
                            year_report=year_report, quarter_report=quarter_report,
                            length_report=to_int(row.get("lengthReport"), 0) or None,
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
                            to_int(row.get("lengthReport"), 0) or None,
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
                        number = to_float(row.get(raw_key))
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




def norm_floor_set(floor_arg: str) -> set[str]:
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




def trim_period_rows(
    rows: list[dict[str, Any]],
    period_kind: str,
    max_years: int,
    max_quarters: int,
) -> list[dict[str, Any]]:
    if not rows:
        return []

    if period_kind == "YEAR":
        cap = max_years if max_years > 0 else len(rows)
        sorted_rows = sorted(rows, key=lambda r: to_int(r.get("yearReport") or r.get("year"), 0), reverse=True)
        return sorted_rows[:cap]

    cap = max_quarters if max_quarters > 0 else len(rows)

    def _yq(r: dict[str, Any]) -> tuple[int, int]:
        y = to_int(r.get("yearReport") or r.get("year"), 0)
        q = to_int(r.get("quarterReport") or r.get("quarter") or r.get("lengthReport"), 0)
        return (y, q)

    sorted_rows = sorted(rows, key=_yq, reverse=True)
    return sorted_rows[:cap]




def ensure_wide_table(conn: sqlite3.Connection, table: str, fields: list[str]) -> None:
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

        ensure_wide_table(conn, table, fields)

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
