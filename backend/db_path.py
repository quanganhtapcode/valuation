"""One place that knows where each SQLite database lives.

Use ``db_file("screening")``. Each database can be moved with its env var;
otherwise it lives in ``<project root>/data/sqlite``.
"""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SQLITE_DIR = ROOT / "data" / "sqlite"

# name -> (env var that overrides the path, file name in data/sqlite)
DATABASES: dict[str, tuple[str, str]] = {
    "company": ("VCI_COMPANY_DB_PATH", "vci_company.sqlite"),
    "financials": ("VCI_FINANCIAL_STATEMENT_DB_PATH", "vci_financials.sqlite"),
    "index_history": ("INDEX_HISTORY_DB_PATH", "vci_index_history.sqlite"),
    "macro": ("FIREANT_MACRO_DB_PATH", "fireant_macro.sqlite"),
    "news_events": ("VCI_NEWS_EVENTS_DB_PATH", "vci_news_events.sqlite"),
    "prices": ("PRICE_HISTORY_DB_PATH", "vci_price_history.sqlite"),
    "ratio_daily": ("VCI_RATIO_DAILY_DB_PATH", "vci_ratio_daily.sqlite"),
    "screening": ("VCI_SCREENING_DB_PATH", "vci_screening.sqlite"),
    "shareholders": ("VCI_SHAREHOLDERS_DB_PATH", "vci_shareholders.sqlite"),
    "stats_financial": ("VCI_STATS_FINANCIAL_DB_PATH", "vci_stats_financial.sqlite"),
    "technical": ("VCI_TECHNICAL_DB_PATH", "vci_technical.sqlite"),
    "valuation": ("VCI_VALUATION_DB_PATH", "vci_valuation.sqlite"),
    "valuation_cache": ("VALUATION_CACHE_DB_PATH", "valuation_cache.sqlite"),
}


def db_file(name: str, path: str | None = None) -> str:
    """Absolute path of a database: ``path`` argument, then env var, then data/sqlite."""
    env_var, filename = DATABASES[name]
    chosen = path or os.getenv(env_var)
    if chosen:
        return str(Path(chosen).expanduser().resolve())
    return str(SQLITE_DIR / filename)
