"""Stable columns for analytical SQLite snapshots and opt-in market exports."""
from __future__ import annotations

import math
import re

from backend.security_master import current_exchange


def percentage_points(fraction: float | None) -> float | None:
    """VCI statistics are fractions, even when the absolute value exceeds one."""
    if fraction is None:
        return None
    try:
        value = float(fraction) * 100
    except (ValueError, TypeError, OverflowError):
        return None
    return value if math.isfinite(value) else None


def exchange_code(value: str | None) -> str | None:
    # Keep provider statuses (OTC, STOP, OTHER) distinguishable from missing data.
    return current_exchange(value) or (str(value or "").strip().upper() or None)


def report_filter(period: str) -> str:
    return "quarter_report = 5" if period == "year" else "quarter_report BETWEEN 1 AND 4"


# Explicit units: screener percentages already use points; index and breadth use fractions.
ALIASES = {
    "ticker": "symbol", "trading_date": "date", "time": "date", "tradingDate": "date",
    "organ_name": "name", "en_organ_name": "name_en",
    "floor": "exchange", "marketPrice": "price_vnd", "marketCap": "market_cap_vnd",
    "accumulatedVolume": "volume", "accumulatedValue": "value_vnd",
    "dailyPriceChangePercent": "change_pct", "ttmPe": "pe_ttm", "ttmPb": "pb_ttm",
    "ttmRoe": "roe_ttm_pct", "netMargin": "net_margin_pct", "grossMargin": "gross_margin_pct",
    "revenueGrowthYoy": "revenue_yoy_pct", "npatmiGrowthYoyQm1": "npatmi_yoy_qm1_pct",
    "viSector": "sector", "enSector": "sector_en", "fetched_at": "fetched_at_utc",
    "openIndex": "open_points", "highestIndex": "high_points", "lowestIndex": "low_points",
    "closeIndex": "close_points", "indexChange": "change_points",
    "percentIndexChange": "change_pct", "totalVolume": "volume", "totalValue": "value_vnd",
    "buy_value": "buy_value_vnd", "sell_value": "sell_value_vnd",
    "above_percent": "above_pct", "tab": "event_type", "public_date": "published_date",
    "day_sale_outstanding": "days_sales_outstanding",
    "create_date": "source_created_at", "update_date": "source_updated_at",
    "year_report": "year", "quarter_report": "quarter",
    "after_tax_margin": "net_margin_pct", "net_interest_margin": "nim_pct",
    "casa_ratio": "casa_pct", "percentage": "ownership_pct", "shares": "shares_outstanding",
    "market_cap": "market_cap_vnd",
}
FRACTIONS = {
    "percentIndexChange", "above_percent", "percentage", "roe", "roa", "gross_margin",
    "after_tax_margin", "net_interest_margin", "casa_ratio", "npl", "ldr", "car",
    "dividend_yield", "pre_tax_margin", "loans_growth", "deposit_growth", "ebit_margin", "roic",
}
PRICE_STATUS = """CASE
    WHEN open IS NULL OR high IS NULL OR low IS NULL OR close IS NULL THEN 'missing_ohlc'
    WHEN min(open, high, low, close) <= 0 THEN 'nonpositive_ohlc'
    WHEN high < max(open, low, close) OR low > min(open, high, close) THEN 'outside_range'
    WHEN volume IS NULL OR volume < 0 OR volume != CAST(volume AS INTEGER) THEN 'invalid_volume'
    ELSE 'ok' END"""


def metric_name(field: str) -> str:
    if field == "cir":
        return "cir_pct"
    return ALIASES.get(field, field + "_pct" if field in FRACTIONS else field)


def projection(table: str, fields: list[str]) -> dict[str, str]:
    """Return {standard name: SQL expression}; only registered source fields enter SQL."""
    result = {}
    for field in fields:
        if not re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*", field):
            raise ValueError(f"Unsafe field {field!r}")
        name = ALIASES.get(field, field)
        expr = field
        if name == "symbol":
            expr = f"NULLIF(upper(trim({field})), '')"
        elif table == "companies" and field == "floor":
            # The source also uses floor for statuses such as STOP and OTHER.
            expr = """coalesce((SELECT sm.exchange FROM security_master sm
                        WHERE sm.ticker = companies.ticker AND sm.is_active = 1),
                        CASE WHEN upper(trim(floor)) = 'HSX' THEN 'HOSE'
                             WHEN upper(trim(floor)) IN ('HOSE','HNX','UPCOM') THEN upper(trim(floor)) END)"""
            result["source_listing_code"] = "NULLIF(upper(trim(floor)), '')"
        elif name == "exchange":
            expr = f"CASE upper(trim({field})) WHEN 'HSX' THEN 'HOSE' ELSE NULLIF(upper(trim({field})), '') END"
        elif field in FRACTIONS:
            name = metric_name(field)
            expr = f"{field} * 100.0"
        elif field == "cir":
            name, expr = "cir_pct", "abs(cir) * 100.0"
        elif field == "public_date" and table in ("income_statement", "balance_sheet", "cash_flow", "note"):
            expr = "nullif(substr(public_date, 1, 10), '1970-01-01')"
        elif table == "shareholders" and field == "public_date":
            expr = "nullif(public_date, '1753-01-01')"
        elif table == "shareholders" and field == "update_date":
            name = "updated_date"
        elif table == "stock_metrics_provenance" and field == "field":
            result["source_field"] = "field"
            changes = {key: metric_name(key) for key in sorted(set(ALIASES) | FRACTIONS | {"cir"})}
            expr = "CASE field " + " ".join(
                f"WHEN '{key}' THEN '{target}'" for key, target in changes.items()
            ) + " ELSE field END"
        elif field == "quarter_report":
            expr = "CASE WHEN quarter_report BETWEEN 1 AND 4 THEN quarter_report END"
        elif field == "period_kind":
            name = "period"
            expr = "lower(period_kind)"
        elif table == "stock_price_history" and field in ("open", "high", "low", "close"):
            name += "_vnd"
        elif table == "macro_series" and field == "close":
            name = "value"
        elif table == "valuation_history":
            if field == "date":
                name = "date"
            elif field in ("open", "high", "low", "close", "ema50", "vnindex"):
                name += "_points"
        elif field in ("organ_name", "en_organ_name", "viSector", "enSector", "title", "owner_name", "owner_name_en"):
            expr = f"NULLIF(trim({field}), '')"
        if name in result or not re.fullmatch("[a-z][a-z0-9_]*", name):
            raise ValueError(f"Conflicting or nonstandard field {table}.{name}")
        result[name] = expr
    if table == "stock_price_history":
        result["quality_status"] = PRICE_STATUS
    if table in ("stats_financial_history", "stock_metrics_provenance"):
        result["period"] = "CASE WHEN quarter_report = 5 THEN 'year' WHEN quarter_report BETWEEN 1 AND 4 THEN 'quarter' END"
    return result


def select_columns(mapping: dict[str, str]) -> str:
    return ", ".join(f'{expr} AS "{name}"' for name, expr in mapping.items())


def chart_percent(value: float | None) -> float | None:
    points = percentage_points(value)
    return round(points, 2) if points is not None else None
