from __future__ import annotations

import os

from backend.sqlite_utils import read_connection


def _normalize_index_token(index: str) -> str:
    return "".join(ch for ch in str(index or "").upper() if ch.isalnum())


def _index_aliases(index: str) -> list[str]:
    raw = str(index or "").strip()
    if not raw:
        return []

    norm = _normalize_index_token(raw)
    alias_map = {
        "VNINDEX": ["VNINDEX"],
        "VN30": ["VN30"],
        "HNXINDEX": ["HNXIndex", "HNXINDEX"],
        "HNXUPCOMINDEX": ["HNXUpcomIndex", "HNXUPCOMINDEX"],
        "UPCOM": ["HNXUpcomIndex", "HNXUPCOMINDEX"],
    }
    canonical = alias_map.get(norm)
    if canonical:
        return canonical

    # Unknown token: still try raw value as-is and upper-case variant.
    variants = [raw]
    upper = raw.upper()
    if upper != raw:
        variants.append(upper)
    return variants


def resolve_index_db_path(*, base_dir: str, index: str) -> str | None:
    # Preferred unified DB (all indices in one file)
    unified_candidates = [
        os.path.join(base_dir, "data", "sqlite", "vci_index_history.sqlite"),
        os.path.join(base_dir, "data", "sqlite", "index_history.sqlite"),
        os.path.join(base_dir, "data", "sqlite", "vci_market_indices.sqlite"),
    ]
    for unified in unified_candidates:
        if os.path.exists(unified):
            return unified

    fetch_dir = os.path.join(base_dir, "data", "sqlite")
    for token in _index_aliases(index):
        db_path = os.path.join(fetch_dir, f"{token}.sqlite")
        if os.path.exists(db_path):
            return db_path

        db_path_alt = os.path.join(fetch_dir, f"{token}Index.sqlite")
        if os.path.exists(db_path_alt):
            return db_path_alt
    return None


def read_index_history(*, db_path: str, days: int, index: str | None = None,
                       before: str | None = None, compact: bool = False) -> list[dict]:
    with read_connection(db_path) as conn:
        cur = conn.cursor()

        index_symbol: str | None = None
        if index:
            aliases = _index_aliases(index)
            index_symbol = aliases[0] if aliases else str(index).strip()

        # Unified DB path: filter by symbol when table supports it.
        columns = [row[1] for row in cur.execute("PRAGMA table_info(market_index_history)").fetchall()]
        has_symbol = "symbol" in columns
        conditions: list[str] = []
        params: list[str | int] = []
        if has_symbol and index_symbol:
            aliases = _index_aliases(index_symbol)
            placeholders = ",".join("?" * len(aliases))
            conditions.append(f"symbol IN ({placeholders})")
            params.extend(aliases)
        if before:
            conditions.append("tradingDate < ?")
            params.append(before)
        where = f" WHERE {' AND '.join(conditions)}" if conditions else ""
        projection = "*"
        if compact:
            # Older per-index databases can omit either volume column.
            volume = [f"NULLIF({name}, 0)" for name in ("totalVolume", "totalMatchVolume") if name in columns]
            volume_sql = f"COALESCE({', '.join(volume)}, 0)" if volume else "0"
            close_sql = "closeIndex" if "closeIndex" in columns else "NULL"
            projection = f"tradingDate, {close_sql} AS closeIndex, {volume_sql} AS totalVolume"
        cur.execute(
            f"SELECT {projection} FROM market_index_history{where} ORDER BY tradingDate DESC LIMIT ?",
            (*params, days),
        )
        return [dict(row) for row in cur]
