from __future__ import annotations

import json
import math
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from backend.db import db_file
from backend.db import read_connection

MARKET_TZ = timezone(timedelta(hours=7))
MAX_AGE = {"ONE_HOUR": timedelta(hours=2), "ONE_DAY": timedelta(days=4), "ONE_WEEK": timedelta(days=8)}


def default_technical_db_path() -> str:
    return db_file("technical")


def _provider_snapshot(db_path: str, clean_symbol: str, clean_timeframe: str) -> Optional[dict[str, Any]]:
    try:
        with read_connection(db_path) as conn:
            row = conn.execute(
                """
                SELECT raw_json, fetched_at_utc
                FROM technical_snapshots
                WHERE ticker = ? AND timeframe = ?
                LIMIT 1
                """,
                (clean_symbol, clean_timeframe),
            ).fetchone()
    except (sqlite3.Error, OSError):
        return None

    if not row:
        return None

    raw_json = row["raw_json"]
    fetched_at_utc = row["fetched_at_utc"]

    try:
        raw = json.loads(raw_json) if raw_json else {}
    except (TypeError, ValueError):
        return None

    if not isinstance(raw, dict) or not raw:
        return None

    payload = raw.get("data")
    if not isinstance(payload, dict):
        payload = raw

    return {
        "success": bool(raw.get("successful", raw.get("success", True))),
        "symbol": clean_symbol,
        "timeframe": clean_timeframe,
        "fetched_at_utc": fetched_at_utc,
        "serverDateTime": raw.get("serverDateTime"),
        "traceId": raw.get("traceId"),
        "status": raw.get("status"),
        "code": raw.get("code"),
        "msg": raw.get("msg"),
        "data": payload,
    }


def _daily_pivots(symbol: str, now: datetime) -> Optional[dict[str, Any]]:
    # Use only completed daily candles. During trading the current bar is provisional.
    today = now.date()
    last_day = today if now.hour >= 15 else today - timedelta(days=1)
    try:
        with read_connection(db_file("prices")) as conn:
            row = conn.execute(
                """SELECT time, high, low, close FROM stock_price_history
                   WHERE symbol = ? AND time BETWEEN ? AND ?
                   ORDER BY time DESC LIMIT 1""",
                (symbol, (today - MAX_AGE["ONE_DAY"]).isoformat(), last_day.isoformat()),
            ).fetchone()
        if row is None:
            return None
        high, low, close = (float(row[key]) for key in ("high", "low", "close"))
    except (OSError, sqlite3.Error, TypeError, ValueError):
        return None
    if not all(math.isfinite(v) for v in (high, low, close)) or not 0 < low <= close <= high:
        return None

    pivot = (high + low + close) / 3
    spread = high - low
    levels = {
        "pivotPoint": pivot,
        "support1": 2 * pivot - high,
        "resistance1": 2 * pivot - low,
        "support2": pivot - spread,
        "resistance2": pivot + spread,
        # Third levels follow Vietcap, whose own pivots serve the 1H and 1W frames.
        "support3": 2 * pivot - high - spread,
        "resistance3": 2 * pivot - low + spread,
    }
    for i, ratio in enumerate((0.382, 0.618, 1), 1):
        levels[f"fibSupport{i}"] = pivot - ratio * spread
        levels[f"fibResistance{i}"] = pivot + ratio * spread
    return {
        "success": True,
        "symbol": symbol,
        "timeframe": "ONE_DAY",
        "data": {
            "timeFrame": "ONE_DAY",
            "source": "daily_ohlc",
            "sessionDate": row["time"],
            "pivot": {key: value if value > 0 else None for key, value in levels.items()},
        },
    }


def query_technical_snapshot(db_path: str, symbol: str, timeframe: str) -> Optional[dict[str, Any]]:
    symbol, timeframe = symbol.strip().upper(), timeframe.strip().upper()
    if not symbol or timeframe not in MAX_AGE:
        return None
    now = datetime.now(MARKET_TZ)
    provider = _provider_snapshot(db_path, symbol, timeframe)
    provider_time = None
    if provider and provider["success"]:
        try:
            fetched = datetime.fromisoformat(provider["fetched_at_utc"])
            # Re-caching the same upstream response must not renew its indicators.
            server_stamp = provider.get("serverDateTime")
            if server_stamp:
                server = datetime.fromisoformat(server_stamp)
                fetched = min(fetched, server if server.tzinfo else server.replace(tzinfo=timezone.utc))
            # So is an indicator whose last candle is old, as for a stock that stopped trading.
            if matched := provider["data"].get("matchTime"):
                fetched = min(fetched, datetime.fromtimestamp(int(matched) / 1000, MARKET_TZ))
            if fetched.tzinfo and timedelta(0) <= now - fetched <= MAX_AGE[timeframe]:
                provider_time = fetched.astimezone(MARKET_TZ)
        except (TypeError, ValueError, OverflowError, OSError):
            pass
    if timeframe == "ONE_DAY" and (daily := _daily_pivots(symbol, now)):
        if not provider_time or daily["data"]["sessionDate"] > provider_time.date().isoformat():
            return daily
        # Levels always come from our last completed session, whoever supplies the indicators.
        return {**provider, "data": {**provider["data"], "pivot": daily["data"]["pivot"],
                                     "sessionDate": daily["data"]["sessionDate"]}}
    return provider if provider_time else None
