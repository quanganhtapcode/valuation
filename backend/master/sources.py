"""The databases the /master page may open. Nothing outside this list is reachable."""

from __future__ import annotations

import os
from pathlib import Path

from backend.db import DATABASES, ROOT, SQLITE_DIR, db_file

OTHERS = {
    "foreign": ("VCI_FOREIGN_DB_PATH", SQLITE_DIR / "vci_foreign.sqlite"),
    "funds": ("FUNDS_DB_PATH", ROOT / "data" / "funds.sqlite"),
    "macro_prices": ("", SQLITE_DIR / "macro_history.sqlite"),
    "market_news": ("", SQLITE_DIR / "vci_market_news.sqlite"),
    "notes_backup": ("", SQLITE_DIR / "vci_financials_notes_fallback.sqlite"),
    "event_snapshots": ("", SQLITE_DIR / "event_snapshots.sqlite"),
    "p2p": ("", SQLITE_DIR / "p2p_history.sqlite"),
    # Visitor IP addresses: shown only here, behind the password.
    "export_log": ("", ROOT / "data" / "export_log.sqlite"),
}


def source_file(name: str) -> Path | None:
    """The file of a listed database; None for any other name or a missing file."""
    if name in DATABASES:
        path = Path(db_file(name))
    elif name in OTHERS:
        variable, default = OTHERS[name]
        path = Path((variable and os.getenv(variable)) or default)
    else:
        return None
    return path if path.is_file() else None


def sources() -> list[dict]:
    found = []
    for name in sorted({*DATABASES, *OTHERS}):
        path = source_file(name)
        if path:
            stat = path.stat()
            found.append({"id": name, "size": stat.st_size, "updated": stat.st_mtime})
    return found
