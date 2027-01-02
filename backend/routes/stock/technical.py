from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

import requests

from flask import Blueprint, jsonify, request

from backend.cache import cache_get_ns, cache_set_ns
from backend.routes.market.http_headers import VCI_HEADERS
from backend.services.technicals import MARKET_TZ, MAX_AGE, default_technical_db_path, query_technical_snapshot
from backend.singleflight import singleflight
from backend.utils import validate_stock_symbol
from backend.services.api_payloads import compact_technical


logger = logging.getLogger(__name__)

ALLOWED_TIMEFRAMES = {"ONE_HOUR", "ONE_DAY", "ONE_WEEK"}
TIMEFRAME_ALIASES = {"1H": "ONE_HOUR", "1D": "ONE_DAY", "1W": "ONE_WEEK"}


def _resolve_timeframe(route_timeframe: str | None) -> str:
    timeframe = (request.args.get("timeframe") or route_timeframe or "ONE_DAY").strip().upper()
    timeframe = TIMEFRAME_ALIASES.get(timeframe, timeframe)
    if timeframe not in ALLOWED_TIMEFRAMES:
        raise ValueError(f"Unsupported timeframe: {timeframe}")
    return timeframe


@singleflight
def _live_snapshot(symbol: str, frame: str) -> dict | None:
    key = f"{symbol}:{frame}"
    cached = cache_get_ns("stock_technical", key)
    if cached is not None:
        return cached or None

    url = f"https://iq.vietcap.com.vn/api/iq-insight-service/v1/company/{symbol}/technical/{frame}"
    try:
        response = requests.get(url, headers=VCI_HEADERS, timeout=(1, 2))
        response.raise_for_status()
        raw = response.json()
        data = raw.get("data") if isinstance(raw, dict) else None
        if not isinstance(data, dict) or not raw.get("successful") or data.get("timeFrame") != frame:
            raise ValueError("Invalid technical snapshot")
        now = datetime.now(timezone.utc)
        stamp = datetime.fromisoformat(raw["serverDateTime"])
        if not stamp.tzinfo:
            stamp = stamp.replace(tzinfo=timezone.utc)
        # The last trade may be on Friday even for a current weekend response.
        matched = datetime.fromtimestamp(int(data["matchTime"]) / 1000, MARKET_TZ)
        if not (-timedelta(minutes=1) <= now - stamp <= MAX_AGE[frame]
                and -timedelta(minutes=1) <= now - matched <= MAX_AGE["ONE_DAY"]):
            raise ValueError("Stale technical snapshot")
        if not all(isinstance(data.get(k), list) and all(isinstance(row, dict) for row in data[k])
                   for k in ("movingAverages", "oscillators")):
            raise ValueError("Invalid indicators")
        snapshot = {**raw, "success": True, "symbol": symbol, "timeframe": frame,
                    "fetched_at_utc": now.isoformat(), "data": {**data, "matchTime": matched.isoformat()}}
    except (requests.RequestException, ValueError, KeyError, TypeError, OverflowError, OSError) as exc:
        logger.debug("Technical feed unavailable for %s/%s: %s", symbol, frame, exc)
        cache_set_ns("stock_technical", key, {}, ttl=60)
        return None
    cache_set_ns("stock_technical", key, snapshot, ttl=300)
    return snapshot


def register(stock_bp: Blueprint) -> None:
    @stock_bp.route("/stock/<symbol>/technical")
    @stock_bp.route("/stock/<symbol>/technical/<timeframe>")
    def api_stock_technical(symbol: str, timeframe: str | None = None):
        """Supplement missing SQLite indicators with a short-lived Vietcap response."""
        try:
            is_valid, clean_symbol = validate_stock_symbol(symbol)
            if not is_valid:
                return jsonify({"success": False, "error": clean_symbol}), 400

            clean_timeframe = _resolve_timeframe(timeframe)
            db_path = default_technical_db_path()
            snapshot = query_technical_snapshot(db_path, clean_symbol, clean_timeframe)
            # The stored daily indicators are from the last close, so they only stand in for the live ones.
            if not snapshot or clean_timeframe == "ONE_DAY":
                live = _live_snapshot(clean_symbol, clean_timeframe)
                if live and snapshot and snapshot["data"].get("sessionDate"):
                    # Preserve the completed-session levels shown in Overview.
                    daily = snapshot["data"]
                    if live["data"]["matchTime"][:10] >= daily["sessionDate"]:
                        snapshot = {**live, "data": {**live["data"], "pivot": daily["pivot"],
                                                     "sessionDate": daily["sessionDate"]}}
                elif live:
                    snapshot = live
            if not snapshot:
                return jsonify({
                    "success": False,
                    "error": f"No technical snapshot available for {clean_symbol} {clean_timeframe}",
                    "symbol": clean_symbol,
                    "timeframe": clean_timeframe,
                }), 404

            return jsonify(compact_technical(snapshot) if request.args.get("compact") == "1" else snapshot)
        except ValueError as exc:
            return jsonify({"success": False, "error": str(exc)}), 400
        except Exception as exc:
            logger.exception("technical route error for %s/%s", symbol, timeframe)
            return jsonify({"success": False, "error": str(exc)}), 500
