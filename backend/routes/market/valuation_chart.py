from __future__ import annotations

import hashlib
import json
import logging
import math
import os
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import requests as http_requests
from flask import Blueprint, jsonify, request

from backend.db import db_file
from backend.db import read_connection

from backend.services.market_sessions import expected_session_date

from .chart_payload import compact_chart_payload
from .deps import cache_func, cache_ttl
from .http_headers import VCI_HEADERS


logger = logging.getLogger(__name__)

_VCI_INDEX_VALUATION_URL = (
    "https://trading.vietcap.com.vn/api/iq-insight-service/v1/market-watch/index-valuation"
)
_VCI_OHLC_URL = "https://trading.vietcap.com.vn/api/chart/OHLCChart/gap-chart"
_VCI_BREADTH_URL = "https://iq.vietcap.com.vn/api/iq-insight-service/v1/market-watch/breadth"

# SQLite written daily by scripts/fetch/vci_valuation.py
_VALUATION_SQLITE = Path(db_file("valuation"))


_INDEX_ID_TO_VCI_SYMBOL = {
    '1': 'VNINDEX',
    '2': 'HNXIndex',
    '9': 'HNXUpcomIndex',
    '11': 'VN30',
}

# SELECT-level expressions (used in CTE definition)
_SCREENER_PE_EXPR = "COALESCE(s.ttmPe, rd_latest.pe, sf_latest.pe)"
_SCREENER_PB_EXPR = "COALESCE(s.ttmPb, rd_latest.pb, sf_latest.pb)"
_SCREENER_ROE_EXPR = "COALESCE(s.ttmRoe, CASE WHEN sf_latest.roe IS NOT NULL THEN sf_latest.roe * 100.0 END)"
_SCREENER_NET_MARGIN_EXPR = "COALESCE(s.netMargin, CASE WHEN sf_latest.after_tax_margin IS NOT NULL THEN sf_latest.after_tax_margin * 100.0 END)"
_SCREENER_GROSS_MARGIN_EXPR = "COALESCE(s.grossMargin, CASE WHEN sf_latest.gross_margin IS NOT NULL THEN sf_latest.gross_margin * 100.0 END)"
_SCREENER_MCAP_EXPR = "COALESCE(s.marketCap, sf_latest.market_cap)"

# ORDER BY uses CTE aliases, not raw expressions — enables correct sorting
_SCREENER_SORT_COLUMNS = {
    "ticker": "ticker",
    "price": "marketPrice",
    "market_cap": "marketCap",
    "pe": "ttmPe",
    "pb": "ttmPb",
    "roe": "ttmRoe",
    "net_margin": "netMargin",
    "gross_margin": "grossMargin",
    "net_profit_growth": "npatmiGrowthYoyQm1",
    "revenue_growth": "revenueGrowthYoy",
    "daily_change": "dailyPriceChangePercent",
    "value": "accumulatedValue",
    "volume": "accumulatedVolume",
    "exchange": "exchange",
    "sector": "sector",
    "upside_pct": "upside_pct",
}

# WHERE-clause filter expressions (must use table/join aliases, not CTE aliases)
_SCREENER_NUMERIC_FILTER_COLUMNS = {
    "price": "s.marketPrice",
    "market_cap": _SCREENER_MCAP_EXPR,
    "pe": _SCREENER_PE_EXPR,
    "pb": _SCREENER_PB_EXPR,
    "roe": _SCREENER_ROE_EXPR,
    "net_margin": _SCREENER_NET_MARGIN_EXPR,
    "gross_margin": _SCREENER_GROSS_MARGIN_EXPR,
    "net_profit_growth": "s.npatmiGrowthYoyQm1",
    "revenue_growth": "s.revenueGrowthYoy",
    "daily_change": "s.dailyPriceChangePercent",
    "value": "s.accumulatedValue",
    "volume": "s.accumulatedVolume",
    "upside_pct": "v.upside_pct",
}


def _normalize_metric(metric: str | None) -> str:
    value = str(metric or "both").strip().lower()
    if value in {"pe", "pb", "both"}:
        return value
    return "both"


def _parse_float_or_none(value: str | None):
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    result = float(text)
    if not math.isfinite(result):
        raise ValueError('Numeric filters must be finite')
    return result


def _time_frame_to_cutoff(time_frame: str) -> date | None:
    """Return the inclusive start date for the given time frame, or None for ALL."""
    frame = str(time_frame or "ALL").strip().upper()
    if frame in {"", "ALL"}:
        return None
    today = date.today()
    if frame == "YTD":
        return date(today.year, 1, 1)
    if frame == "6M":
        month = today.month - 6
        year = today.year
        while month <= 0:
            month += 12
            year -= 1
        return date(year, month, min(today.day, 28))
    if frame == "1Y":
        return date(today.year - 1, today.month, min(today.day, 28))
    if frame == "2Y":
        return date(today.year - 2, today.month, min(today.day, 28))
    if frame == "5Y":
        return date(today.year - 5, today.month, min(today.day, 28))
    return None


def _fetch_vci_index_valuation_series(
    *,
    metric: str,
    com_group_code: str = "VNINDEX",
    time_frame: str = "ALL",
) -> list[dict[str, Any]]:
    response = http_requests.get(
        _VCI_INDEX_VALUATION_URL,
        timeout=20,
        headers=VCI_HEADERS,
        params={
            "type": metric,
            "comGroupCode": com_group_code,
            "timeFrame": time_frame,
        },
    )
    response.raise_for_status()
    payload = response.json()
    values = ((payload or {}).get("data") or {}).get("values") or []
    out: list[dict[str, Any]] = []
    for item in values:
        if not isinstance(item, dict):
            continue
        date = str(item.get("date") or "").strip()
        raw_value = item.get("value")
        if not date or raw_value is None:
            continue
        try:
            value = float(raw_value)
        except (TypeError, ValueError):
            continue
        out.append({"date": date, "value": value})
    return out


def _fetch_vnindex_ohlc_series(*, count_back: int = 5000) -> list[dict[str, Any]]:
    import time as _time
    from datetime import datetime, timezone
    payload = {
        "timeFrame": "ONE_DAY",
        "symbols": ["VNINDEX"],
        "to": int(_time.time()),
        "countBack": count_back,
    }
    response = http_requests.post(
        _VCI_OHLC_URL,
        timeout=20,
        headers=VCI_HEADERS,
        json=payload,
    )
    response.raise_for_status()
    data = response.json()
    if not isinstance(data, list) or not data:
        return []
    item = data[0]
    timestamps = item.get("t") or []
    opens = item.get("o") or []
    highs = item.get("h") or []
    lows = item.get("l") or []
    closes = item.get("c") or []
    volumes = item.get("v") or []
    accumulated_volumes = item.get("accumulatedVolume") or []
    accumulated_values = item.get("accumulatedValue") or []
    out: list[dict[str, Any]] = []
    for i, ts in enumerate(timestamps):
        try:
            date_str = datetime.fromtimestamp(int(ts), tz=timezone.utc).strftime("%Y-%m-%d")
            close = float(closes[i]) if i < len(closes) and closes[i] is not None else None
            out.append(
                {
                    "date": date_str,
                    "value": close,
                    "open": float(opens[i]) if i < len(opens) and opens[i] is not None else None,
                    "high": float(highs[i]) if i < len(highs) and highs[i] is not None else None,
                    "low": float(lows[i]) if i < len(lows) and lows[i] is not None else None,
                    "close": close,
                    "volume": float(volumes[i]) if i < len(volumes) and volumes[i] is not None else None,
                    "accumulated_volume": (
                        float(accumulated_volumes[i])
                        if i < len(accumulated_volumes) and accumulated_volumes[i] is not None
                        else None
                    ),
                    "accumulated_value": (
                        float(accumulated_values[i])
                        if i < len(accumulated_values) and accumulated_values[i] is not None
                        else None
                    ),
                }
            )
        except (TypeError, ValueError):
            continue
    return out


def _attach_ema50(series: list[dict[str, Any]], period: int = 50) -> list[dict[str, Any]]:
    if not series:
        return series

    multiplier = 2 / (period + 1)
    ema: float | None = None
    warmup: list[float] = []

    for item in series:
        if item.get("ema50") is not None:
            try:
                ema = float(item["ema50"])
            except (TypeError, ValueError):
                ema = None
            continue

        raw_price = item.get("close")
        if raw_price is None:
            raw_price = item.get("value")
        if raw_price is None:
            item["ema50"] = None
            continue

        try:
            price = float(raw_price)
        except (TypeError, ValueError):
            item["ema50"] = None
            continue

        if ema is None:
            warmup.append(price)
            if len(warmup) < period:
                item["ema50"] = None
                continue
            ema = sum(warmup[-period:]) / period
        else:
            ema = (price - ema) * multiplier + ema

        item["ema50"] = float(ema)

    return series


def _read_valuation_from_sqlite(
    cutoff_date: date | None = None,
    *,
    before: date | None = None,
    limit: int | None = None,
) -> dict[str, Any] | None:
    """Read a date-indexed history slice; paged reads never load the full table."""
    db = _VALUATION_SQLITE
    if not db.exists():
        return None
    try:
        with read_connection(db) as conn:
            conditions = ["(vnindex IS NOT NULL OR pe IS NOT NULL OR pb IS NOT NULL)"]
            parameters: list[Any] = []
            if cutoff_date:
                conditions.append("date >= ?")
                parameters.append(cutoff_date.isoformat())
            if before:
                conditions.append("date < ?")
                parameters.append(before.isoformat())
            where = "WHERE " + " AND ".join(conditions)
            order = "DESC LIMIT ?" if limit is not None else "ASC"
            if limit is not None:
                parameters.append(limit + 1)
            rows = conn.execute(
                f"SELECT date, pe, pb, vnindex, open, high, low, close, ema50, volume "
                f"FROM valuation_history {where} ORDER BY date {order}",
                parameters,
            ).fetchall()
            if not rows and (limit is None or before is None):
                return None
            has_more = limit is not None and len(rows) > limit
            if limit is not None:
                rows = list(reversed(rows[:limit]))
            latest = conn.execute(
                "SELECT date FROM valuation_history WHERE "
                "vnindex IS NOT NULL OR pe IS NOT NULL OR pb IS NOT NULL "
                "ORDER BY date DESC LIMIT 1"
            ).fetchone() if limit is not None else None
            try:
                stat_rows = conn.execute(
                    "SELECT metric, average, plus_one_sd, plus_two_sd, minus_one_sd, minus_two_sd "
                    "FROM valuation_stats"
                ).fetchall()
            except Exception:
                stat_rows = []

        data = [
            {
                "date":    row["date"],
                "vnindex": row["vnindex"],
                "open":    row["open"],
                "high":    row["high"],
                "low":     row["low"],
                "close":   row["close"],
                "ema50":   row["ema50"],
                "pe":      row["pe"],
                "pb":      row["pb"],
                "volume":  row["volume"],
            }
            for row in rows
            if row["vnindex"] is not None or row["pe"] is not None or row["pb"] is not None
        ]

        stats: dict[str, Any] = {}
        for sr in stat_rows:
            stats[sr["metric"]] = {
                "average":    sr["average"],
                "plusOneSD":  sr["plus_one_sd"],
                "plusTwoSD":  sr["plus_two_sd"],
                "minusOneSD": sr["minus_one_sd"],
                "minusTwoSD": sr["minus_two_sd"],
            }

        result = {"data": data, "stats": stats}
        if limit is not None:
            result["data_as_of"] = latest["date"] if latest else None
            result["pagination"] = {
                "hasMore": has_more,
                "nextBefore": data[0]["date"] if has_more and data else None,
            }
        return result
    except Exception as exc:
        logger.warning("Failed to read valuation SQLite: %s", exc)
        return None


def _read_ema_breadth_from_sqlite(limit: int = 260) -> list[dict[str, Any]]:
    db = _VALUATION_SQLITE
    if not db.exists():
        return []

    try:
        with read_connection(db) as conn:
            table_exists = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='ema_breadth_history'"
            ).fetchone()
            if not table_exists:
                return []

            rows = conn.execute(
                "SELECT trading_date, above_count, total_count, above_percent "
                "FROM ema_breadth_history ORDER BY trading_date DESC LIMIT ?",
                (max(30, min(limit, 4000)),),
            ).fetchall()

        out: list[dict[str, Any]] = []
        for row in reversed(rows):
            above = int(row["above_count"] or 0)
            total = int(row["total_count"] or 0)
            below = max(0, total - above)
            percent = float(row["above_percent"]) if row["above_percent"] is not None else (above / total if total > 0 else 0.0)
            out.append(
                {
                    "date": row["trading_date"],
                    "aboveEma50": above,
                    "belowEma50": below,
                    "total": total,
                    "abovePercent": percent,
                }
            )
        return out
    except Exception as exc:
        logger.warning("Failed to read EMA50 breadth SQLite: %s", exc)
        return []


def _read_ema_breadth_live(limit: int = 260) -> list[dict[str, Any]]:
    try:
        response = http_requests.get(
            _VCI_BREADTH_URL,
            timeout=20,
            headers=VCI_HEADERS,
            params={
                "condition": "EMA50",
                "exchange": "HSX,HNX,UPCOM",
                "enNumberOfDays": "ALL",
            },
        )
        response.raise_for_status()
        payload = response.json()
        rows = payload.get("data") if isinstance(payload, dict) else []
        if not isinstance(rows, list):
            return []

        out: list[dict[str, Any]] = []
        for item in rows:
            try:
                date_value = str(item.get("tradingDate") or "").strip()
                if not date_value:
                    continue
                above = int(float(item.get("count") or 0))
                total = int(float(item.get("total") or 0))
                if total <= 0:
                    continue
                percent_raw = item.get("percent")
                percent = float(percent_raw) if percent_raw is not None else (above / total)
                out.append(
                    {
                        "date": date_value,
                        "aboveEma50": above,
                        "belowEma50": max(0, total - above),
                        "total": total,
                        "abovePercent": percent,
                    }
                )
            except Exception:
                continue

        out.sort(key=lambda x: x.get("date") or "")
        return out[-max(30, min(limit, 4000)):]
    except Exception as exc:
        logger.warning("Failed to read EMA50 breadth live: %s", exc)
        return []


def fetch_vci_index_valuation_payload(
    *,
    metric: str = "both",
    com_group_code: str = "VNINDEX",
    time_frame: str = "ALL",
) -> dict[str, Any]:
    cutoff = _time_frame_to_cutoff(time_frame)

    # SQLite path (VNINDEX only) — use as base, then patch with live Vietcap OHLC for recent missing bars
    if com_group_code.upper() == "VNINDEX":
        sqlite_data = _read_valuation_from_sqlite(cutoff_date=cutoff)
        if sqlite_data:
            existing_dates = {row["date"] for row in sqlite_data["data"]}
            # Fetch recent Vietcap OHLC to fill today / yesterday if not in SQLite
            try:
                # Completed-session bars already exist in SQLite. Avoid a
                # provider round trip on cold cache hits and every weekend.
                session = expected_session_date(datetime.now(timezone.utc))
                recent_ohlc = ([] if session in existing_dates else
                               _fetch_vnindex_ohlc_series(count_back=5))
                for bar in _attach_ema50(recent_ohlc):
                    d = bar["date"]
                    if d not in existing_dates:
                        sqlite_data["data"].append({
                            "date":    d,
                            "vnindex": bar.get("value"),
                            "open":    bar.get("open"),
                            "high":    bar.get("high"),
                            "low":     bar.get("low"),
                            "close":   bar.get("close"),
                            "ema50":   bar.get("ema50"),
                            "pe":      None,
                            "pb":      None,
                            "volume":  bar.get("volume"),
                        })
                if recent_ohlc:
                    sqlite_data["data"].sort(key=lambda r: r["date"])
            except Exception as exc:
                logger.debug("Vietcap OHLC patch skipped: %s", exc)
            return {
                "success": True,
                "source": "SQLite+Vietcap",
                "index": com_group_code,
                "timeFrame": time_frame,
                "stats": sqlite_data["stats"],
                "data": sqlite_data["data"],
            }

    # Live VCI fallback — merge pe/pb/vnindex series by date
    selected = _normalize_metric(metric)
    pe_series_raw: list[dict[str, Any]] = []
    pb_series_raw: list[dict[str, Any]] = []
    if selected in {"pe", "both"}:
        pe_series_raw = _fetch_vci_index_valuation_series(
            metric="pe", com_group_code=com_group_code, time_frame=time_frame
        )
    if selected in {"pb", "both"}:
        pb_series_raw = _fetch_vci_index_valuation_series(
            metric="pb", com_group_code=com_group_code, time_frame=time_frame
        )
    vnindex_raw: list[dict[str, Any]] = []
    if com_group_code.upper() == "VNINDEX":
        try:
            vnindex_raw = _fetch_vnindex_ohlc_series()
        except Exception as exc:
            logger.warning("Failed to fetch VNINDEX OHLC: %s", exc)

    by_date: dict[str, dict[str, Any]] = {}
    for item in pe_series_raw:
        by_date.setdefault(item["date"], {})["pe"] = item["value"]
    for item in pb_series_raw:
        by_date.setdefault(item["date"], {})["pb"] = item["value"]
    for item in _attach_ema50(vnindex_raw):
        row = by_date.setdefault(item["date"], {})
        row["vnindex"] = item.get("value")
        row["ema50"] = item.get("ema50")
        row["volume"] = item.get("volume")

    cutoff_str = cutoff.isoformat() if cutoff else None
    data = [
        {
            "date": d,
            "vnindex": v.get("vnindex"),
            "ema50": v.get("ema50"),
            "pe": v.get("pe"),
            "pb": v.get("pb"),
            "volume": v.get("volume"),
        }
        for d, v in sorted(by_date.items())
        if cutoff_str is None or d >= cutoff_str
    ]

    return {
        "success": True,
        "source": "VCI",
        "index": com_group_code,
        "timeFrame": time_frame,
        "stats": {},
        "data": data,
    }


def register(market_bp: Blueprint) -> None:
    @market_bp.route("/pe-chart")
    @market_bp.route("/index-valuation-chart")
    def api_market_pe_chart():
        metric = _normalize_metric(request.args.get("metric", "both"))
        index = (request.args.get("index") or "VNINDEX").strip().upper()
        time_frame = (request.args.get("timeFrame") or "ALL").strip().upper()
        paged = "limit" in request.args or "before" in request.args
        if paged:
            try:
                limit = int(request.args.get("limit", "250"))
                before_raw = request.args.get("before")
                before = date.fromisoformat(before_raw) if before_raw else None
                if (
                    not 1 <= limit <= 500 or index != "VNINDEX"
                    or "timeFrame" in request.args
                    or (before_raw is not None and
                        (before is None or before.isoformat() != before_raw))
                ):
                    raise ValueError("Invalid history page")
            except (ValueError, TypeError):
                return jsonify({
                    "error": "Use limit=1..500 and an optional before=YYYY-MM-DD "
                             "for VNINDEX; omit timeFrame",
                }), 400
            stored = _read_valuation_from_sqlite(before=before, limit=limit)
            if stored is None:
                response = jsonify({"error": "Historical data is temporarily unavailable"})
                response.headers["Cache-Control"] = "no-store"
                response.headers["Retry-After"] = "30"
                return response, 503
            latest = stored["data_as_of"]
            payload = {
                "success": True, "source": "SQLite", "index": index,
                "stats": stored["stats"], "data": stored["data"],
                "pagination": stored["pagination"], "data_as_of": latest,
                "stale": bool(latest and latest < expected_session_date(datetime.now(timezone.utc))),
            }
            if request.args.get("compact") == "1":
                payload = compact_chart_payload(payload)
            response = jsonify(payload)
            response.headers["Cache-Control"] = "public, max-age=0, s-maxage=5"
            return response
        # The interactive chart must never wait for the external provider.
        # Scheduled ingestion supplies history; the quote stream supplies live prices.
        if request.args.get("snapshot") == "1" and index == "VNINDEX":
            stored = _read_valuation_from_sqlite(cutoff_date=_time_frame_to_cutoff(time_frame))
            if not stored or not stored.get("data"):
                response = jsonify({"error": "Historical data is temporarily unavailable"})
                response.headers["Cache-Control"] = "no-store"
                response.headers["Retry-After"] = "30"
                return response, 503
            latest = stored["data"][-1]["date"]
            payload = {
                "success": True, "source": "SQLite", "index": index,
                "timeFrame": time_frame, "stats": stored["stats"],
                "data": stored["data"], "data_as_of": latest,
                "stale": latest < expected_session_date(datetime.now(timezone.utc)),
            }
            if request.args.get("compact") == "1":
                payload = compact_chart_payload(payload)
            response = jsonify(payload)
            response.headers["Cache-Control"] = "public, max-age=0, s-maxage=5"
            return response

        cache_key = f"index_valuation_{index}_{time_frame}_{metric}"

        def fetch_index_valuation():
            return fetch_vci_index_valuation_payload(
                metric=metric, com_group_code=index, time_frame=time_frame
            )

        try:
            data, is_cached = cache_func()(cache_key, cache_ttl().get("pe_chart", 3600), fetch_index_valuation)
            if request.args.get("compact") == "1":
                data = compact_chart_payload(data)
            resp = jsonify(data)
            resp.headers["X-Cache"] = "HIT" if is_cached else "MISS"
            return resp
        except Exception as e:
            logger.error(f"Index valuation proxy error: {e}")
            return jsonify({"error": str(e)}), 500

    @market_bp.route('/ema50-breadth')
    def api_market_ema50_breadth():
        try:
            days = int(request.args.get("days", "260"))
        except Exception:
            days = 260
        days = max(30, min(days, 4000))

        cache_key = f"ema50_breadth_{days}"

        def fetch_breadth():
            series = _read_ema_breadth_from_sqlite(limit=days)
            source = "SQLite"
            if not series:
                series = _read_ema_breadth_live(limit=days)
                source = "VCI-live"
            if not series:
                return {"success": False, "data": []}
            latest = series[-1]
            return {
                "success": True,
                "source": source,
                "condition": "EMA50",
                "data": series,
                "latest": latest,
            }

        try:
            data, is_cached = cache_func()(cache_key, cache_ttl().get("pe_chart", 3600), fetch_breadth)
            resp = jsonify(data)
            resp.headers["X-Cache"] = "HIT" if is_cached else "MISS"
            return resp
        except Exception as exc:
            logger.error("EMA50 breadth error: %s", exc)
            return jsonify({"success": False, "data": []}), 500

    @market_bp.route('/screener/icb-sectors')
    def api_market_screener_icb_sectors():
        """Return distinct ICB sector hierarchy from vci_company.sqlite."""
        company_db_path = db_file("company")
        if not company_db_path or not os.path.exists(company_db_path):
            return jsonify({"success": False, "error": "Company DB not found"}), 500
        try:
            with read_connection(company_db_path) as conn:
                rows = conn.execute(
                    """
                    SELECT DISTINCT
                        icb_name1, icb_name2, icb_code1, icb_code2
                    FROM active_stocks
                    WHERE icb_name2 IS NOT NULL AND icb_name2 != ''
                    ORDER BY icb_name1, icb_name2
                    """
                ).fetchall()
            sectors = [
                {
                    "icb_name1": row["icb_name1"],
                    "icb_name2": row["icb_name2"],
                    "icb_code1": row["icb_code1"],
                    "icb_code2": row["icb_code2"],
                }
                for row in rows
            ]
            return jsonify({"success": True, "sectors": sectors})
        except Exception as exc:
            logger.error("ICB sectors error: %s", exc)
            return jsonify({"success": False, "error": str(exc)}), 500

    @market_bp.route('/screener')
    def api_market_screener():
        db_path = db_file("screening")
        if not db_path or not os.path.exists(db_path):
            return jsonify({"success": False, "error": "Screener DB not found"}), 500

        val_cache_path = db_file("valuation_cache")
        has_valuation_cache = bool(val_cache_path and os.path.exists(val_cache_path))
        ratio_db_path = db_file("ratio_daily")
        has_ratio_db = bool(ratio_db_path and os.path.exists(ratio_db_path))
        stats_db_path = db_file("stats_financial")
        has_stats_db = bool(stats_db_path and os.path.exists(stats_db_path))
        company_db_path = db_file("company")
        has_company_db = bool(company_db_path and os.path.exists(company_db_path))


        try:
            page = max(1, int(request.args.get("page", "1")))
        except Exception:
            page = 1
        try:
            page_size = int(request.args.get("page_size", "50"))
        except Exception:
            page_size = 50
        page_size = max(10, min(page_size, 200))
        offset = (page - 1) * page_size

        sort_key = (request.args.get("sort_by", "market_cap") or "market_cap").strip().lower()
        sort_col = _SCREENER_SORT_COLUMNS.get(sort_key, "marketCap")
        sort_order = (request.args.get("sort_order", "desc") or "desc").strip().lower()
        sort_order_sql = "ASC" if sort_order == "asc" else "DESC"

        where_clauses = ["s.ticker IS NOT NULL", "s.ticker != ''"]
        params: list = []

        q = (request.args.get("q", "") or "").strip()
        if q:
            where_clauses.append("(UPPER(s.ticker) LIKE ? OR UPPER(s.viOrganShortName) LIKE ? OR UPPER(s.enOrganShortName) LIKE ?)")
            q_like = f"%{q.upper()}%"
            params.extend([q_like, q_like, q_like])

        exchange = (request.args.get("exchange", "") or "").strip().upper()
        if exchange:
            exchanges = [x.strip().upper() for x in exchange.split(",") if x.strip()]
            if exchanges:
                placeholders = ",".join(["?"] * len(exchanges))
                where_clauses.append(f"UPPER(s.exchange) IN ({placeholders})")
                params.extend(exchanges)

        board = (request.args.get("board", "") or "").strip().upper()
        if board:
            if board not in ("PRIME", "STANDARD"):
                return jsonify({"success": False, "error": "board must be PRIME or STANDARD"}), 400
            where_clauses.append("b.board = ?")
            params.append(board)

        sector = (request.args.get("sector", "") or "").strip()
        if sector:
            where_clauses.append("c.icb_name2 = ?")
            params.append(sector)

        tickers_param = (request.args.get("tickers", "") or "").strip()
        if tickers_param:
            tickers_list = [ticker.strip().upper() for ticker in tickers_param.split(",") if ticker.strip()]
            if tickers_list:
                placeholders = ",".join(["?"] * len(tickers_list))
                where_clauses.append(f"UPPER(s.ticker) IN ({placeholders})")
                params.extend(tickers_list)

        try:
            for key, column in _SCREENER_NUMERIC_FILTER_COLUMNS.items():
                min_val = _parse_float_or_none(request.args.get(f"{key}_min"))
                max_val = _parse_float_or_none(request.args.get(f"{key}_max"))
                if min_val is not None:
                    where_clauses.append(f"{column} >= ?")
                    params.append(min_val)
                if max_val is not None:
                    where_clauses.append(f"{column} <= ?")
                    params.append(max_val)
        except ValueError:
            return jsonify({"success": False, "error": "Invalid numeric filter value"}), 400

        where_sql = " AND ".join(where_clauses)

        attachments: list[tuple[str, str]] = []
        if has_valuation_cache:
            attachments.append((val_cache_path, 'vc'))
        if has_ratio_db:
            attachments.append((ratio_db_path, 'rd'))
        if has_stats_db:
            attachments.append((stats_db_path, 'sf'))
        if has_company_db:
            attachments.append((company_db_path, 'co'))

        # Direct JOINs (both tables have unique ticker as PK — no ROW_NUMBER needed)
        valuation_join = (
            "LEFT JOIN vc.valuations v ON s.ticker = v.symbol"
            if has_valuation_cache
            else "LEFT JOIN (SELECT NULL AS symbol, NULL AS upside_pct, NULL AS intrinsic_value WHERE 0) v ON 0"
        )
        ratio_join = (
            "LEFT JOIN rd.ratio_daily rd_latest ON s.ticker = rd_latest.ticker"
            if has_ratio_db
            else "LEFT JOIN (SELECT NULL AS ticker, NULL AS pe, NULL AS pb WHERE 0) rd_latest ON 0"
        )
        stats_join = (
            "LEFT JOIN sf.stats_financial sf_latest ON s.ticker = sf_latest.ticker"
            if has_stats_db
            else "LEFT JOIN (SELECT NULL AS ticker, NULL AS pe, NULL AS pb, NULL AS roe, NULL AS gross_margin, NULL AS after_tax_margin, NULL AS market_cap WHERE 0) sf_latest ON 0"
        )
        company_join = (
            "JOIN co.active_stocks c ON s.ticker = c.ticker"
            if has_company_db
            else "LEFT JOIN (SELECT NULL AS ticker, NULL AS icb_name1, NULL AS icb_name2, NULL AS icb_name3, NULL AS icb_name4, NULL AS icb_code1, NULL AS icb_code2, NULL AS icb_code3, NULL AS icb_code4 WHERE 0) c ON 0"
        )
        board_join = (
            "LEFT JOIN co.hose_boards b ON s.ticker = b.ticker"
            if has_company_db
            else "LEFT JOIN (SELECT NULL AS ticker, NULL AS board WHERE 0) b ON 0"
        )
        from_clause = f"FROM screening_data s {valuation_join} {ratio_join} {stats_join} {company_join} {board_join}"

        # Cache key based on all request params (120s TTL)
        cache_params = {k: v for k, v in request.args.items()}
        cache_key = "screener_" + hashlib.md5(
            json.dumps(cache_params, sort_keys=True).encode()
        ).hexdigest()[:12]

        def _run_query():
            with read_connection(db_path) as conn:
                for attachment_path, alias in attachments:
                    try:
                        uri = Path(attachment_path).resolve().as_uri() + '?mode=ro'
                        conn.execute(f"ATTACH DATABASE ? AS {alias}", (uri,))
                    except Exception as exc:
                        logger.warning("Could not attach sqlite database (%s): %s", alias, exc)

                # CTE materialises computed columns once; ORDER BY uses aliases — fixes sort by PE/PB/etc.
                cte_sql = f"""
                    WITH base AS (
                        SELECT
                            s.ticker,
                            s.exchange,
                            b.board,
                            s.marketPrice,
                            {_SCREENER_MCAP_EXPR} AS marketCap,
                            s.dailyPriceChangePercent,
                            {_SCREENER_PE_EXPR} AS ttmPe,
                            {_SCREENER_PB_EXPR} AS ttmPb,
                            {_SCREENER_ROE_EXPR} AS ttmRoe,
                            {_SCREENER_NET_MARGIN_EXPR} AS netMargin,
                            {_SCREENER_GROSS_MARGIN_EXPR} AS grossMargin,
                            s.npatmiGrowthYoyQm1,
                            s.revenueGrowthYoy,
                            s.accumulatedValue,
                            s.accumulatedVolume,
                            s.viOrganShortName,
                            s.enOrganShortName,
                            s.viSector,
                            s.enSector,
                            c.icb_name1, c.icb_name2, c.icb_name3, c.icb_name4,
                            c.icb_code1, c.icb_code2, c.icb_code3, c.icb_code4,
                            COALESCE(c.icb_name2, s.viSector) AS sector,
                            v.intrinsic_value,
                            v.upside_pct
                        {from_clause}
                        WHERE {where_sql}
                    )
                """

                total_row = conn.execute(
                    cte_sql + "SELECT COUNT(1) AS c FROM base",
                    params,
                ).fetchone()
                total_count = total_row["c"]

                rows = conn.execute(
                    cte_sql + f"""
                    SELECT * FROM base
                    ORDER BY {sort_col} {sort_order_sql} NULLS LAST, ticker ASC
                    LIMIT ? OFFSET ?
                    """,
                    [*params, page_size, offset],
                ).fetchall()

            # Convert Row objects to dicts before connection closes (cache-safe)
            items_out = []
            for row in rows:
                items_out.append(
                    {
                        "ticker": row["ticker"],
                        "name": row["viOrganShortName"] or row["enOrganShortName"] or row["ticker"],
                        "exchange": row["exchange"],
                        "board": row["board"],
                        "sector": row["sector"] or row["enSector"],
                        "icbName1": row["icb_name1"],
                        "icbName2": row["icb_name2"],
                        "icbName3": row["icb_name3"],
                        "icbName4": row["icb_name4"],
                        "icbCode1": row["icb_code1"],
                        "icbCode2": row["icb_code2"],
                        "icbCode3": row["icb_code3"],
                        "icbCode4": row["icb_code4"],
                        "marketPrice": row["marketPrice"],
                        "marketCap": row["marketCap"],
                        "dailyPriceChangePercent": row["dailyPriceChangePercent"],
                        "ttmPe": row["ttmPe"],
                        "ttmPb": row["ttmPb"],
                        "ttmRoe": row["ttmRoe"],
                        "netMargin": row["netMargin"],
                        "grossMargin": row["grossMargin"],
                        "npatmiGrowthYoyQm1": row["npatmiGrowthYoyQm1"],
                        "revenueGrowthYoy": row["revenueGrowthYoy"],
                        "accumulatedValue": row["accumulatedValue"],
                        "accumulatedVolume": row["accumulatedVolume"],
                        "intrinsicValue": row["intrinsic_value"],
                        "upsidePct": row["upside_pct"],
                    }
                )
            return total_count, items_out

        try:
            (total, items), _cached = cache_func()(cache_key, 120, _run_query)

            return jsonify(
                {
                    "success": True,
                    "items": items,
                    "total": total,
                    "page": page,
                    "pageSize": page_size,
                    "sortBy": sort_key,
                    "sortOrder": sort_order_sql.lower(),
                    "hasValuationData": has_valuation_cache,
                }
            )
        except Exception as exc:
            logger.error("Screener query error: %s", exc)
            return jsonify({"success": False, "error": "Screener query failed"}), 500
