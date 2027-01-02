"""Build a local, indexed analytical snapshot. Run as python -m scripts.build_standard_data."""
from __future__ import annotations

import json
import os
import sqlite3
import tempfile
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from backend.db import db_file
from backend.market_standard import projection, select_columns
from backend.routes.market_exports import DATASETS

OUTPUT = Path(__file__).resolve().parents[1] / "data" / "standard" / "market.sqlite"
STATEMENTS = ("balance_sheet", "income_statement", "cash_flow", "note")
KEYS = {
    "companies": "symbol", "hose_boards": "symbol", "screener": "symbol", "stock_prices": "symbol,date",
    "adjusted_prices": "symbol,date",
    "index_prices": "symbol,date", "index_valuations": "date",
    "daily_ratios": "symbol,date", "market_breadth": "date",
    "foreign_flow": "date,minute", "macro_series": "symbol,date", "fund_nav": "symbol,date",
    "stats_financial": "symbol", "stats_financial_history": "symbol,year,period,quarter",
    "statement_metrics": "section,field", "macro_catalog": "symbol", "macro_sources": "symbol,priority",
    **{table: "symbol,year,period,quarter" for table in STATEMENTS},
}


def sources():
    for key, dataset in DATASETS.items():
        if key == "macro-prices":
            # The same names as in macro_history.sqlite.
            for table in ("macro_series", "macro_catalog", "macro_sources"):
                yield table, dataset.path(), table, None
            continue
        yield key.replace("-", "_"), dataset.path(), dataset.table, dataset.fields
    for table in ("stats_financial", "stats_financial_history", "stock_metrics_provenance"):
        yield table, db_file("stats_financial"), table, None
    yield "shareholders", db_file("shareholders"), "shareholders", None
    for table in (*STATEMENTS, "statement_metrics", "statement_provenance"):
        yield table, db_file("financials"), table, None


def copy_table(conn, name, table, fields, *, refresh=False, schema="src"):
    available = {row[1]: row[2].upper() for row in conn.execute(f'PRAGMA {schema}.table_info("{table}")')}
    if not available:
        raise ValueError(f"Missing source table {table}")
    if fields is None:
        fields = [f for f in available if f not in {"raw_json", "values_json"}]
    if set(fields) - set(available):
        raise ValueError(f"Missing columns in {table}: {set(fields) - set(available)}")
    mapping = projection(table, fields)
    # Expressions in CREATE TABLE AS would otherwise lose their declared SQLite type.
    types = {}
    for field, expr in mapping.items():
        if field.endswith("_pct"):
            kind = "REAL"
        elif field == "quarter":
            kind = "INTEGER"
        else:
            kind = available.get(expr, "TEXT")
        if kind not in ("INT", "INTEGER", "REAL", "TEXT"):
            raise ValueError(f"Unexpected type for {name}.{field}: {kind}")
        types[field] = kind
    columns = ", ".join(f'"{field}" {kind}' for field, kind in types.items())
    if refresh:
        existing = {row[1]: row[2] for row in conn.execute(f'PRAGMA main.table_info("{name}")')}
        if name == "statement_metrics":
            existing.pop("label_source", None)
        if existing != types:
            raise ValueError(f"Schema changed for {name}, rebuild the snapshot")
        conn.execute(f'DELETE FROM main."{name}"')
        conn.execute("DELETE FROM field_dictionary WHERE dataset=?", (name,))
    else:
        conn.execute(f'CREATE TABLE "{name}" ({columns}) STRICT')
    names = ", ".join(f'"{field}"' for field in mapping)
    conn.execute(f'INSERT INTO "{name}" ({names}) SELECT {select_columns(mapping)} FROM {schema}."{table}"')
    count = conn.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0]
    if not count or count != conn.execute(f'SELECT COUNT(*) FROM {schema}."{table}"').fetchone()[0]:
        raise ValueError(f"Empty or incomplete snapshot: {name}")
    if not refresh and name in KEYS:
        # SQLite allows multiple NULLs in a unique index. Collapse missing annual quarters.
        key = KEYS[name].replace("quarter", "coalesce(quarter,0)")
        conn.execute(f'CREATE UNIQUE INDEX "{name}_key" ON "{name}" ({key})')
    for field in mapping:
        if field == "date" or field.endswith("_date"):
            if conn.execute(f"""SELECT 1 FROM "{name}" WHERE {field} IS NOT NULL
                    AND {field} IS NOT date({field}, '+0 days') LIMIT 1""").fetchone():
                raise ValueError(f"Invalid calendar date in {name}.{field}")
        if field.endswith("_utc"):
            if conn.execute(f"""SELECT 1 FROM "{name}" WHERE {field} IS NOT NULL AND
                    (datetime({field}) IS NULL OR (substr({field}, -6) != '+00:00'
                    AND substr({field}, -1) != 'Z')) LIMIT 1""").fetchone():
                raise ValueError(f"Invalid UTC timestamp in {name}.{field}")
    if "symbol" in mapping:
        if conn.execute(f'SELECT 1 FROM "{name}" WHERE symbol IS NULL LIMIT 1').fetchone():
            raise ValueError(f"Empty symbol in {name}")
    if "period" in mapping:
        if conn.execute(f"""SELECT 1 FROM "{name}" WHERE period IS NULL
            OR period NOT IN ('year','quarter') OR year IS NULL
            OR (period='year') != (quarter IS NULL) LIMIT 1""").fetchone():
            raise ValueError(f"Invalid period in {name}")
    conn.executemany("INSERT INTO field_dictionary VALUES (?,?,?,?,?)",
                     [(name, field, table, expr, types[field]) for field, expr in mapping.items()])
    return count


def enrich_labels(conn):
    """Match on statement section as well as code. Never invent missing labels."""
    path = Path(__file__).resolve().parents[1] / "config" / "vci_field_codes.json"
    labels = json.loads(path.read_text(encoding="utf-8"))
    if not conn.execute("SELECT 1 FROM pragma_table_info('statement_metrics') WHERE name='label_source'").fetchone():
        conn.execute("ALTER TABLE statement_metrics ADD COLUMN label_source TEXT")
    conn.execute("""UPDATE statement_metrics SET label_source='statement_metrics'
                    WHERE title_vi IS NOT NULL OR title_en IS NOT NULL""")
    for section, entries in labels.items():
        for entry in entries:
            code = (entry.get("field") or "").lower()
            if not code or entry.get("source") == "fallback_code":
                continue
            titles = [entry.get(k) for k in ("titleVi", "titleEn", "fullTitleVi", "fullTitleEn")]
            titles = [t.strip() if t and t.strip().lower() != code else None for t in titles]
            if any(titles[:2]):
                conn.execute("""UPDATE statement_metrics SET title_vi=?, title_en=?,
                    full_title_vi=coalesce(full_title_vi,?), full_title_en=coalesce(full_title_en,?),
                    label_source='vci_field_codes.json'
                    WHERE section=? AND field=? AND label_source IS NULL""", (*titles, section, code))
    conn.execute("""INSERT INTO field_dictionary VALUES
        ('statement_metrics','label_source','statement_metrics','statement_metrics or config/vci_field_codes.json','TEXT')""")


def validate_snapshot(conn):
    if conn.execute("""SELECT 1 FROM stock_metrics_provenance p
            WHERE NOT EXISTS (SELECT 1 FROM field_dictionary d
                WHERE d.dataset='stats_financial_history' AND d.field=p.field) LIMIT 1""").fetchone():
        raise ValueError("Unmapped metric provenance")
    if conn.execute("""SELECT 1 FROM screener s LEFT JOIN companies c USING(symbol)
            WHERE s.exchange IS NULL OR s.exchange IS NOT c.exchange LIMIT 1""").fetchone():
        raise ValueError("Active listings disagree with the security master")


def build(output: Path = OUTPUT):
    output = output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        path = Path(tmp) / "snapshot.sqlite"
        with closing(sqlite3.connect(path.as_uri(), uri=True)) as conn:
            conn.executescript("""
                CREATE TABLE field_dictionary(dataset TEXT, field TEXT, source_table TEXT,
                    source_expression TEXT, data_type TEXT, PRIMARY KEY(dataset, field));
                CREATE TABLE inventory(dataset TEXT PRIMARY KEY, source_file TEXT,
                    row_count INTEGER, copied_at_utc TEXT);
            """)
            attached = None
            for name, source, table, fields in sources():
                source = Path(source).resolve()
                if source != attached:
                    if attached is not None:
                        conn.commit()
                        conn.execute("DETACH src")
                    conn.execute("ATTACH DATABASE ? AS src", (source.as_uri() + "?mode=ro",))
                    started = datetime.now(timezone.utc).isoformat()
                    conn.execute("BEGIN")
                    attached = source
                count = copy_table(conn, name, table, fields)
                conn.execute("INSERT INTO inventory VALUES (?,?,?,?)",
                             (name, source.name, count, started))
                print(name, count, flush=True)
            conn.commit()
            conn.execute("DETACH src")
            enrich_labels(conn)
            conn.executescript("""
                CREATE VIEW missing_labels AS SELECT section, field FROM statement_metrics WHERE label_source IS NULL;
                CREATE VIEW valid_stock_prices AS SELECT * FROM stock_prices WHERE quality_status='ok';
                CREATE VIEW price_issues AS SELECT * FROM stock_prices WHERE quality_status!='ok';
                CREATE INDEX news_symbol_date ON news_events(symbol,published_date);
                CREATE INDEX owners_symbol ON shareholders(symbol);
                PRAGMA user_version=2;
            """)
            validate_snapshot(conn)
            if conn.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
                raise ValueError("SQLite integrity check failed")
        os.replace(path, output)


if __name__ == "__main__":
    build()
