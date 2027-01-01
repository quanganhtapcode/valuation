
import warnings
warnings.filterwarnings("ignore", message="pkg_resources is deprecated as an API.*", category=UserWarning)

# Load environment variables FIRST
import os
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.env'))

import logging
import json
from json import JSONDecodeError
import time
import queue
from datetime import datetime
from flask import Flask, g, jsonify, request
from flask.json.provider import DefaultJSONProvider
from flask_compress import Compress
from flask_sock import Sock
from werkzeug.exceptions import HTTPException

# Import refactored data source modules
from backend.services import GoldService, export_log
from backend.extensions import init_provider
from backend.routes.market import market_bp, init_market_routes
from backend.routes.downloads import download_bp
from backend.routes.market_exports import market_exports_bp
from backend.routes.health import health_bp
from backend.routes.master import master_bp
from backend.routes.public_resources import public_resources_bp
from backend.routes.aliases import register_api_aliases
from backend.routes.stock import stock_bp
from backend.data_sources.vci import VCIClient
from backend.data_sources.ff_ws import ensure_started as ff_ensure_started, get_prices as ff_get_prices, register_client as ff_register, unregister_client as ff_unregister
from backend.telemetry import record_request_latency
from backend.services.api_http import register_api_http
from backend.services.api_contract import register_api_contract

# Initialize Flask App
class _UnsortedJSONProvider(DefaultJSONProvider):
    sort_keys = False
    ensure_ascii = False
    compact = True

app = Flask(__name__)
app.json_provider_class = _UnsortedJSONProvider
app.json = _UnsortedJSONProvider(app)
register_api_http(app)
sock = Sock(app)

# Ensure JSON responses use UTF-8 encoding (display Vietnamese correctly)
app.config['JSON_AS_ASCII'] = False

# Enable gzip compression
compress = Compress()
compress.init_app(app)
register_api_contract(app)
app.config['COMPRESS_MIMETYPES'] = ['application/json', 'text/html', 'text/css', 'text/javascript']
app.config['COMPRESS_LEVEL'] = 6
app.config['COMPRESS_MIN_SIZE'] = 500

# Logging Setup
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# ============ MARKET DATA CACHE ============
# Cache for CafeF market data proxies - reduces API calls by 99%
market_cache = {}
MARKET_CACHE_TTL = {
    'realtime': 15,      # 15 seconds - Synced with frontend poll interval
    'indices': 45,       # 45 seconds - Index data
    'pe_chart': 3600,    # 1 hour - Historical data
    'news': 300,         # 5 minutes - News
    'reports': 600       # 10 minutes - Reports
}

def get_cached_market_data(cache_key: str, ttl_seconds: int, fetch_func, should_cache_func=None):
    """
    Generic cache wrapper for market data.
    Returns cached data if still valid, otherwise fetches fresh data.
    """
    now = datetime.now()
    
    if cache_key in market_cache:
        data, cached_at = market_cache[cache_key]
        age_seconds = (now - cached_at).total_seconds()
        
        if age_seconds < ttl_seconds:
            logger.debug(f"Cache HIT: {cache_key} (age: {age_seconds:.1f}s)")
            return data, True  # Return cached data, is_cached=True
    
    # Cache miss or expired - fetch fresh data
    logger.info(f"Cache MISS: {cache_key} - fetching data...")
    fresh_data = fetch_func()
    
    # Check if we should cache
    do_cache = True
    if should_cache_func:
        try:
            do_cache = should_cache_func(fresh_data)
        except Exception as e:
            logger.error(f"Cache validator error for {cache_key}: {e}")
            do_cache = False # Don't cache on validator error

    # Store in cache
    if do_cache:
        market_cache[cache_key] = (fresh_data, now)
        logger.info(f"Cache STORE: {cache_key} (TTL: {ttl_seconds}s)")
    else:
        logger.warning(f"Cache SKIP: {cache_key} (Validator returned False)")
    
    return fresh_data, False  # Return fresh data, is_cached=False

# Initialize Global Provider
provider = init_provider()

# Initialize market routes with dependencies
init_market_routes(get_cached_market_data, MARKET_CACHE_TTL, GoldService)

# Warm-up: start background price refresh thread immediately so RAM cache is
# populated before the first HTTP request arrives (avoids cold-start latency).
VCIClient.ensure_background_refresh()
ff_ensure_started()

# Register Blueprints
app.register_blueprint(stock_bp, url_prefix='/api')
app.register_blueprint(market_bp)
app.register_blueprint(download_bp)
app.register_blueprint(market_exports_bp)
app.register_blueprint(health_bp)
app.register_blueprint(master_bp)
app.register_blueprint(public_resources_bp)
register_api_aliases(app)
app.after_request(export_log.record)


_ERROR_CODES = {
    400: "BAD_REQUEST",
    401: "UNAUTHORIZED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    408: "REQUEST_TIMEOUT",
    409: "CONFLICT",
    413: "PAYLOAD_TOO_LARGE",
    429: "RATE_LIMITED",
    500: "INTERNAL_ERROR",
    502: "UPSTREAM_ERROR",
    503: "SERVICE_UNAVAILABLE",
    504: "GATEWAY_TIMEOUT",
}


def _error_code(status_code: int) -> str:
    return _ERROR_CODES.get(status_code, "REQUEST_FAILED")


@app.errorhandler(HTTPException)
def api_http_error(error: HTTPException):
    """Return JSON for framework-level errors on the public API."""
    if request.path.startswith("/api/"):
        return jsonify({
            "success": False,
            "error": {
                "code": _error_code(error.code or 500),
                "message": error.description,
            },
        }), error.code
    return error

# CORS Handling
@app.before_request
def _before_request_timer():
    g._request_started_at = time.perf_counter()


@app.after_request
def after_request(response):
    started = getattr(g, '_request_started_at', None)
    if started is not None:
        elapsed_ms = max(0.0, (time.perf_counter() - started) * 1000.0)
        route_rule = request.url_rule.rule if request.url_rule is not None else request.path
        route_key = f"{request.method} {route_rule}"
        record_request_latency(route_key, elapsed_ms)

        timing_value = f"app;dur={elapsed_ms:.2f}"
        existing_timing = response.headers.get('Server-Timing')
        if existing_timing:
            response.headers['Server-Timing'] = f"{existing_timing}, {timing_value}"
        else:
            response.headers['Server-Timing'] = timing_value

    # Endpoint implementations predate a shared error contract and return
    # several error shapes. Normalize every JSON error at the VPS boundary,
    # while leaving successful payloads untouched for backwards compatibility.
    if response.status_code >= 400:
        response.headers['Cache-Control'] = 'no-store'
    if response.status_code >= 400 and response.mimetype == 'application/json':
        payload = response.get_json(silent=True)
        if isinstance(payload, dict):
            error = payload.get('error')
            if not (isinstance(error, dict) and 'code' in error and 'message' in error):
                message = str(error or payload.get('message') or response.status)
                response.set_data(json.dumps({
                    'success': False,
                    'error': {
                        'code': _error_code(response.status_code),
                        'message': message,
                    },
                }, ensure_ascii=False, separators=(",", ":")))

    header = response.headers
    header['Access-Control-Allow-Origin'] = '*'
    header['Access-Control-Allow-Headers'] = 'Content-Type, Authorization'
    header['Access-Control-Allow-Methods'] = 'GET, POST, PUT, PATCH, DELETE, OPTIONS'
    header['Access-Control-Expose-Headers'] = (
        'Content-Disposition, ETag, Retry-After, Server-Timing, X-Source, X-Cache, X-DB, X-Export-Rows, X-API-Schema, X-API-Shape'
    )

    # Compact UTF-8 is the default for every client. Pretty printing is opt-in.
    if response.mimetype == 'application/json':
        pretty_flag = (request.args.get('pretty') or '').strip().lower()
        wants_pretty = pretty_flag in {'1', 'true', 'yes'}
        if wants_pretty:
            raw = response.get_data(as_text=True)
            if raw:
                try:
                    parsed = json.loads(raw)
                    response.set_data(
                        json.dumps(parsed, ensure_ascii=False, indent=2, sort_keys=False) + '\n'
                    )
                except JSONDecodeError:
                    pass

    return response


def _build_indices_payload() -> dict:
    items = VCIClient.get_market_indices() or []
    by_symbol = {}
    for item in items:
        try:
            sym = str(item.get('symbol') or '').upper()
            if sym:
                by_symbol[sym] = item
        except Exception:
            continue

    symbol_map = {
        '1': 'VNINDEX',
        '2': 'HNXINDEX',
        '9': 'HNXUPCOMINDEX',
        '11': 'VN30',
    }

    data = {}
    for index_id, symbol in symbol_map.items():
        item = by_symbol.get(symbol)
        if not item:
            continue
        price = float(item.get('price') or 0)
        ref = float(item.get('refPrice') or 0)
        data[index_id] = {
            'CurrentIndex': price,
            'PrevIndex': ref,
            'Volume': float(item.get('totalShares') or 0),
            'Value': float(item.get('totalValue') or 0),
            'Advances': float(item.get('totalStockIncrease') or 0),
            'Declines': float(item.get('totalStockDecline') or 0),
            'NoChanges': float(item.get('totalStockNoChange') or 0),
            'Ceilings': float(item.get('totalStockCeiling') or 0),
            'Floors': float(item.get('totalStockFloor') or 0),
            'symbol': symbol,
        }

    return {
        'type': 'indices',
        'source': VCIClient.get_indices_source(),
        'serverTs': time.time(),
        'data': data,
    }


@sock.route('/ws/market/indices')
def ws_market_indices(ws):
    """Internal WS stream for frontend: pushes market index updates when data changes."""
    logger.info("WS client connected: /ws/market/indices")

    def _build_fingerprint(payload):
        data = payload.get('data', {})
        src = payload.get('source', 'EMPTY')
        fp_parts = [src]
        for key in ('1', '2', '9', '11'):
            item = data.get(key, {})
            fp_parts.append(f"{key}:{item.get('CurrentIndex', 0)}:{item.get('PrevIndex', 0)}")
        return '|'.join(fp_parts)

    last_ping = time.time()
    try:
        # Send snapshot immediately on connect so client doesn't wait for first change
        initial = _build_indices_payload()
        ws.send(json.dumps(initial, ensure_ascii=False))
        last_fingerprint = _build_fingerprint(initial)

        while True:
            payload = _build_indices_payload()
            fingerprint = _build_fingerprint(payload)

            now = time.time()
            if fingerprint != last_fingerprint:
                ws.send(json.dumps(payload, ensure_ascii=False))
                last_fingerprint = fingerprint
                last_ping = now
            elif now - last_ping >= 30:
                # Keepalive ping: prevents Cloudflare/nginx from closing idle connection
                ws.send(json.dumps({'type': 'ping', 'serverTs': now}))
                last_ping = now

            time.sleep(0.5)
    except Exception as exc:
        logger.info(f"WS client disconnected: /ws/market/indices ({exc})")

def _handle_prices_ws(ws):
    """Internal WS stream for frontend: pushes real-time price updates."""
    logger.info("WS client connected: /ws/market/prices")

    def _orderbook_from_raw(d):
        return {
            'bid': [
                {'price': float(d.get('bp1') or 0), 'volume': float(d.get('bv1') or 0)},
                {'price': float(d.get('bp2') or 0), 'volume': float(d.get('bv2') or 0)},
                {'price': float(d.get('bp3') or 0), 'volume': float(d.get('bv3') or 0)},
            ],
            'ask': [
                {'price': float(d.get('ap1') or 0), 'volume': float(d.get('av1') or 0)},
                {'price': float(d.get('ap2') or 0), 'volume': float(d.get('av2') or 0)},
                {'price': float(d.get('ap3') or 0), 'volume': float(d.get('av3') or 0)},
            ],
        }

    # Send full price snapshot on initial connect
    try:
        current_prices = VCIClient.get_all_prices()
        init_data = {
            sym: {
                'c': day.get('c'),
                'ref': day.get('ref'),
                'cei': day.get('cei'),
                'flo': day.get('flo'),
                'vo': day.get('vo', 0),
                'orderbook': _orderbook_from_raw(day),
            }
            for sym, day in current_prices.items()
            if day.get('c') and day.get('ref')
        }
        ws.send(json.dumps({'type': 'prices_init', 'data': init_data}, ensure_ascii=False, separators=(",", ":")))
    except Exception:
        pass

    q = VCIClient.register_ws_client()
    try:
        while True:
            try:
                updates = q.get(timeout=5)
                if updates:
                    formatted = {
                        sym: {
                            'c': day.get('c'),
                            'ref': day.get('ref'),
                            'cei': day.get('cei'),
                            'flo': day.get('flo'),
                            'vo': float(day.get('vo', 0)),
                            'orderbook': _orderbook_from_raw(day),
                        }
                        for sym, day in updates.items()
                    }
                    ws.send(json.dumps({'type': 'prices_update', 'data': formatted}, ensure_ascii=False, separators=(",", ":")))
            except queue.Empty:
                ws.send(json.dumps({'type': 'tick', 'serverTs': time.time()}))
    except Exception as exc:
        logger.info(f"WS client disconnected: /ws/market/prices ({exc})")
    finally:
        VCIClient.unregister_ws_client(q)

# Register under both paths: direct and Nginx-rewritten
@sock.route('/ws/market/prices')
def ws_market_prices(ws):
    _handle_prices_ws(ws)

@sock.route('/api/ws/market/prices')
def ws_market_prices_api(ws):
    _handle_prices_ws(ws)

@sock.route('/ws/market/ff-prices')
def ws_ff_prices(ws):
    """Stream Forex Factory prices to browser clients."""
    logger.info("WS client connected: /ws/market/ff-prices")
    # Send current snapshot immediately
    try:
        snapshot = ff_get_prices()
        if snapshot:
            ws.send(json.dumps({"type": "ff_snapshot", "data": snapshot}, ensure_ascii=False, separators=(",", ":")))
    except Exception:
        pass

    q = ff_register()
    try:
        while True:
            try:
                update = q.get(timeout=30)
                ws.send(json.dumps({"type": "ff_update", "data": update}, ensure_ascii=False, separators=(",", ":")))
            except queue.Empty:
                ws.send(json.dumps({"type": "ff_ping"}))
    except Exception as exc:
        logger.info("WS client disconnected: /ws/market/ff-prices (%s)", exc)
    finally:
        ff_unregister(q)


if __name__ == "__main__":
    logger.info("Vietnamese Stock Valuation Backend – running on http://0.0.0.0:5000")
    app.run(host="0.0.0.0", port=5000, debug=True)
