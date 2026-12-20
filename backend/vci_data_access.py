"""Unified VCI SQLite data access layer.

Replaces the old monolithic stocks_optimized.db with distributed VCI sources:
- vci_screening.sqlite   → price, market cap, sector, exchange
- vci_stats_financial.sqlite → PE, PB, ROE, ROA, banking KPIs
- vci_ratio_daily.sqlite → daily PE/PB history
- vci_company.sqlite     → company names, ICB sectors, logos
- vci_financials.sqlite  → balance sheet, income statement, cash flow (wide format)
- vci_shareholders.sqlite → shareholder lists
- vci_price_history.sqlite   → daily OHLCV
"""

from __future__ import annotations

import logging
import sqlite3
from contextlib import contextmanager

from backend.market_standard import exchange_code, report_filter
from backend.sqlite_utils import open_readonly, row_dict

from backend.db_path import db_file

logger = logging.getLogger(__name__)


@contextmanager
def _connect(db_path: str):
    """Missing sources may fall back; query errors retain their original cause."""
    try:
        conn = open_readonly(db_path)
    except (OSError, sqlite3.Error) as exc:
        logger.warning("SQLite connect failed for %s: %s", db_path, exc)
        yield None
        return
    try:
        yield conn
    finally:
        conn.close()


class VCIDataAccess:
    """Unified access layer for all VCI SQLite databases."""

    # ── Company info ────────────────────────────────────────────────────
    def get_company_info(self, symbol: str) -> dict | None:
        """Get company name, sector, exchange from vci_company + screening."""
        # Primary: vci_company.sqlite
        db_path = db_file("company")
        with _connect(db_path) as conn:
            if conn is not None:
                row = conn.execute(
                    "SELECT * FROM companies WHERE ticker = ?", (symbol,)
                ).fetchone()
                if row:
                    record = row_dict(row)
                    return {
                        "symbol": record["ticker"],
                        "name": record.get("organ_name") or record.get("short_name") or symbol,
                        "en_name": record.get("en_organ_name") or record.get("en_short_name"),
                        "short_name": record.get("short_name"),
                        "exchange": exchange_code(record.get("floor")),
                        "sector": record.get("en_icb_name3") or record.get("icb_name3") or "Unknown",
                        "sector_lv2": record.get("en_icb_name2") or record.get("icb_name2"),
                        "sector_lv4": record.get("en_icb_name4") or record.get("icb_name4"),
                        "icb_code": record.get("icb_code4") or record.get("icb_code3"),
                        "logo_url": record.get("logo_url"),
                        "isbank": bool(record.get("isbank")),
                    }

        # Fallback: vci_screening.sqlite
        screen_db = db_file("screening")
        with _connect(screen_db) as conn:
            if conn is not None:
                row = conn.execute(
                    "SELECT * FROM screening_data WHERE ticker = ?", (symbol,)
                ).fetchone()
                if row:
                    record = row_dict(row)
                    return {
                        "symbol": record["ticker"],
                        "name": record.get("enOrganName") or record.get("viOrganName") or symbol,
                        "exchange": exchange_code(record.get("exchange")),
                        "sector": record.get("enSector") or record.get("viSector") or "Unknown",
                    }

        return None

    # ── Current ratios (TTM) ────────────────────────────────────────────
    def get_current_ratios(self, symbol: str) -> dict | None:
        """Get latest PE, PB, ROE, ROA, market_cap from vci_stats_financial."""
        db_path = db_file("stats_financial")
        with _connect(db_path) as conn:
            if conn is None:
                return None
            row = conn.execute(
                "SELECT * FROM stats_financial WHERE ticker = ?", (symbol,)
            ).fetchone()
            if row:
                record = row_dict(row)
                return {
                    "pe": record.get("pe"),
                    "pb": record.get("pb"),
                    "ps": record.get("ps"),
                    "roe": record.get("roe"),
                    "roa": record.get("roa"),
                    "gross_margin": record.get("gross_margin"),
                    "net_margin": record.get("after_tax_margin"),
                    "ebit_margin": record.get("ebit_margin"),
                    "current_ratio": record.get("current_ratio"),
                    "quick_ratio": record.get("quick_ratio"),
                    "cash_ratio": record.get("cash_ratio"),
                    "debt_to_equity": record.get("debt_to_equity"),
                    "financial_leverage": record.get("financial_leverage"),
                    "asset_turnover": record.get("asset_turnover"),
                    "inventory_turnover": record.get("inventory_turnover"),
                    "market_cap": record.get("market_cap"),
                    "shares": record.get("shares"),
                    # Banking KPIs
                    "nim": record.get("net_interest_margin"),
                    "car": record.get("car"),
                    "casa": record.get("casa_ratio"),
                    "npl": record.get("npl"),
                    "ldr": record.get("ldr"),
                    "cir": record.get("cir"),
                }
        return None

    # ── Ratio history (quarterly) ───────────────────────────────────────
    def get_ratio_history(self, symbol: str, period: str = "quarter") -> list[dict]:
        """Get reported quarterly or annual ratios, never mixing period types."""
        db_path = db_file("stats_financial")
        with _connect(db_path) as conn:
            if conn is None:
                return []
            # Only select columns that exist in stats_financial_history
            rows = conn.execute(
                f"""
                SELECT ticker, year_report, quarter_report,
                       pe, pb, ps, roe, roa, gross_margin,
                       after_tax_margin, net_interest_margin,
                       car, casa_ratio, npl, ldr, debt_to_equity
                FROM stats_financial_history
                WHERE ticker = ? AND {report_filter(period)}
                ORDER BY year_report ASC, quarter_report ASC
                """,
                (symbol,),
            ).fetchall()
            result = []
            for row in rows:
                record = row_dict(row)
                result.append({
                    "year": record.get("year_report"),
                    "quarter": None if period == "year" else record.get("quarter_report"),
                    "ps": record.get("ps"),
                    "debt_to_equity": record.get("debt_to_equity"),
                    "pe": record.get("pe"),
                    "pb": record.get("pb"),
                    "roe": record.get("roe"),
                    "roa": record.get("roa"),
                    "gross_margin": record.get("gross_margin"),
                    "net_margin": record.get("after_tax_margin"),
                    "nim": record.get("net_interest_margin"),
                    "car": record.get("car"),
                    "casa_ratio": record.get("casa_ratio"),
                    "npl": record.get("npl"),
                    "ldr": record.get("ldr"),
                })
            return result

    # ── Financial statements (wide format) ──────────────────────────────
    def get_financial_statement(
        self, symbol: str, statement_type: str, limit: int = 24
    ) -> list[dict]:
        """Get income/balance/cashflow from vci_financials.sqlite (wide format).

        statement_type: 'income', 'balance', 'cashflow'
        Returns list of dicts with year, quarter, and all field codes.
        """
        table_map = {
            "income": "income_statement",
            "balance": "balance_sheet",
            "cashflow": "cash_flow",
        }
        table = table_map.get(statement_type)
        if not table:
            return []

        db_path = db_file("financials")
        with _connect(db_path) as conn:
            if conn is None:
                return []
            rows = conn.execute(
                f"""
                SELECT * FROM {table}
                WHERE ticker = ?
                ORDER BY year_report DESC, quarter_report DESC
                LIMIT ?
                """,
                (symbol, limit),
            ).fetchall()
            return [row_dict(row) for row in rows] if rows else []

    # ── Shareholders ────────────────────────────────────────────────────
    def get_shareholders(self, symbol: str) -> list[dict]:
        """Get shareholders from vci_shareholders.sqlite."""
        db_path = db_file("shareholders")
        with _connect(db_path) as conn:
            if conn is None:
                return []
            rows = conn.execute(
                """
                SELECT owner_code, owner_name, owner_name_en,
                       position_name, position_name_en,
                       quantity, percentage, owner_type,
                       update_date, public_date
                FROM shareholders
                WHERE ticker = ?
                ORDER BY percentage DESC
                """,
                (symbol,),
            ).fetchall()
            return [row_dict(row) for row in rows] if rows else []

    # ── Price history ───────────────────────────────────────────────────
    def get_price_history(self, symbol: str, limit: int = 250) -> list[dict]:
        """Get daily OHLCV from vci_price_history.sqlite."""
        db_path = db_file("prices")
        with _connect(db_path) as conn:
            if conn is None:
                return []
            rows = conn.execute(
                """
                SELECT time, open, high, low, close, volume
                FROM stock_price_history
                WHERE symbol = ?
                ORDER BY time DESC
                LIMIT ?
                """,
                (symbol, limit),
            ).fetchall()
            return [row_dict(row) for row in rows] if rows else []

    # ── Combined overview (replaces old 'overview' table) ───────────────
    def get_overview_data(self, symbol: str) -> dict:
        """Combined overview with stats/company as primary and screening as fallback.

        Primary for stock-detail:
        - vci_stats_financial.sqlite: ratios, shares/market_cap
        - vci_company.sqlite: identity/sector/exchange
        Fallback:
        - vci_screening.sqlite: snapshot market fields if missing
        """
        result: dict = {"symbol": symbol}

        # 1. Stats financial (PE, PB, ROE, etc.) as primary metrics source
        stats_db = db_file("stats_financial")
        with _connect(stats_db) as conn:
            if conn is not None:
                row = conn.execute(
                    "SELECT * FROM stats_financial WHERE ticker = ?", (symbol,)
                ).fetchone()
                if row:
                    record = row_dict(row)
                    result.update({
                        "pe": record.get("pe"),
                        "pb": record.get("pb"),
                        "ps": record.get("ps"),
                        "roe": record.get("roe"),
                        "roa": record.get("roa"),
                        "eps": record.get("eps"),
                        "bvps": record.get("bvps"),
                        "shares_outstanding": record.get("shares"),
                        "net_margin": record.get("after_tax_margin"),
                        "gross_margin": record.get("gross_margin"),
                        "current_ratio": record.get("current_ratio"),
                        "quick_ratio": record.get("quick_ratio"),
                        "debt_to_equity": record.get("debt_to_equity"),
                        "nim": record.get("net_interest_margin"),
                        "car": record.get("car"),
                        "casa": record.get("casa_ratio"),
                        "npl": record.get("npl"),
                        "ldr": record.get("ldr"),
                        # VCI stores costToIncome as negative (net-income/total-income sign),
                        # take abs() so frontend can display it as a positive CIR %.
                        "cir": abs(record.get("cir")) if record.get("cir") is not None else None,
                    })

        # 2. Company info (name, sector detail) as primary identity source
        company = self.get_company_info(symbol)
        if company:
            # Company info has better sector data (icb_name3/4) - use it for sector
            result.update({
                'name': company.get('name', result.get('name')),
                'sector': company.get('sector'),  # Always prefer company's sector
                'industry': company.get('sector'),
                'sector_lv2': company.get('sector_lv2'),
                'sector_lv4': company.get('sector_lv4'),
                'exchange': company.get('exchange', result.get('exchange')),
                'logo_url': company.get('logo_url'),
                'isbank': company.get('isbank'),
            })

        # 3. Screening snapshot fallback (only fill missing fields)
        screen_db = db_file("screening")
        with _connect(screen_db) as conn:
            if conn is not None:
                row = conn.execute(
                    "SELECT * FROM screening_data WHERE ticker = ?", (symbol,)
                ).fetchone()
                if row:
                    record = row_dict(row)
                    # The live listing supersedes outdated OTC/OTHER company codes.
                    if exchange := exchange_code(record.get("exchange")):
                        result["exchange"] = exchange
                    snapshot = {
                        "current_price": record.get("marketPrice"),
                        "ref_price": record.get("refPrice"),
                        "ceiling": record.get("ceiling"),
                        "floor_price": record.get("floor"),
                        "market_cap": record.get("marketCap"),
                        "price_change_pct": record.get("dailyPriceChangePercent"),
                        "accumulated_volume": record.get("accumulatedVolume"),
                        "accumulated_value": record.get("accumulatedValue"),
                        "sector": record.get("enSector") or record.get("viSector"),
                        "icb_code": record.get("icbCodeLv4") or record.get("icbCodeLv2"),
                    }
                    for key, value in snapshot.items():
                        if result.get(key) is None and value is not None:
                            result[key] = value

        return result
