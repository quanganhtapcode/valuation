"""
/health endpoint — kiểm tra nhanh trạng thái toàn bộ hệ thống.

Checks:
  - vci_price_history.sqlite : OHLCV data freshness
  - data/sqlite/         : index_history, screening, news freshness
  - logs/pipeline.log    : lần chạy cuối + kết quả
  - systemd timer         : lần trigger cuối / tiếp theo (đọc qua subprocess)
"""

from __future__ import annotations

import logging
import os
import sqlite3
import subprocess
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from flask import Blueprint, jsonify, request
from backend.cache import cache_stats, cache_invalidate_namespaces
from backend.services.vci_news_sqlite import news_freshness_minutes
from backend.telemetry import get_latency_metrics
from backend.db import read_connection
from backend.db import db_file
from backend.data_sources.vci import VCIClient
from .stock.cache import _cache_get, _cache_set

logger = logging.getLogger(__name__)
health_bp = Blueprint("health", __name__)

# ─── Path helpers ─────────────────────────────────────────────────────────────

BASE_DIR = Path(__file__).resolve().parents[2]   # project root
VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
MORNINGS = range(1, 6)  # Tue-Sat: the source publishes each session the next morning.


def _fetch_sqlite_dir() -> Path:
    return BASE_DIR / "data" / "sqlite"


def _logs_dir() -> Path:
    return BASE_DIR / "logs"


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _file_age_minutes(path: Path) -> float | None:
    """Trả về số phút kể từ lần sửa cuối; None nếu không tồn tại."""
    try:
        mtime = path.stat().st_mtime
        return round((time.time() - mtime) / 60, 1)
    except OSError:
        return None


def _file_mtime_iso(path: Path) -> str | None:
    try:
        return datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    except OSError:
        return None


def _sqlite_query(db: Path, sql: str, default=None):
    """Chạy 1 câu SQL, trả về fetchone()[0] hoặc default nếu lỗi."""
    if not db.exists():
        return default
    try:
        with read_connection(db, timeout=0.25) as conn:
            row = conn.execute(sql).fetchone()
            return row[0] if row else default
    except Exception:
        return default


def _run(cmd: str) -> str:
    """Chạy shell command, trả về stdout stripped hoặc chuỗi rỗng nếu lỗi."""
    try:
        result = subprocess.run(
            cmd, shell=True, capture_output=True, text=True, timeout=5
        )
        return result.stdout.strip()
    except Exception:
        return ""


def _weekday_job_max_age(hour: int, minute: int, grace: int, now: datetime | None = None,
                         days: range = range(5)) -> int:
    """Minutes since the latest cron start (Mon-Fri by default) that should have finished by now.

    Data older than this missed a scheduled run. `grace` covers runtime and retries.
    """
    now = (now or datetime.now(tz=VN_TZ)).astimezone(VN_TZ)
    start = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    while start.weekday() not in days or start + timedelta(minutes=grace) > now:
        start -= timedelta(days=1)
    return int((now - start).total_seconds() // 60) + 1


def _screener_max_age(now: datetime | None = None) -> int:
    """The screener runs every 30 minutes, 09:00-15:30 Vietnam time, Mon-Fri."""
    now = (now or datetime.now(tz=VN_TZ)).astimezone(VN_TZ)
    # Allow ten minutes for a run to finish, including the first one of the day.
    if now.weekday() < 5 and (9, 10) <= (now.hour, now.minute) < (16, 0):
        return 40
    return _weekday_job_max_age(15, 30, 30, now)


def _overall(checks: dict) -> str:
    """ok nếu tất cả ok, warn nếu có warn nhưng không có error, error nếu có error."""
    statuses = [v.get("status") for v in checks.values() if isinstance(v, dict)]
    if "error" in statuses:
        return "error"
    if "warn" in statuses:
        return "warn"
    return "ok"


# ─── Individual checkers ──────────────────────────────────────────────────────


def _check_sqlite_file(
    name: str,
    db: Path,
    freshness_minutes: int,
    freshness_sql: str | None = None,
    fetched_sql: str | None = None,
) -> dict:
    """Generic checker cho các SQLite files trong data/sqlite/."""
    age = _file_age_minutes(db)

    if not db.exists():
        return {"status": "warn", "message": "file not found"}

    result: dict = {
        "status": "ok" if (age is not None and age < freshness_minutes) else "warn",
        "last_modified": _file_mtime_iso(db),
        "age_minutes": age,
    }

    if freshness_sql:
        val = _sqlite_query(db, freshness_sql)
        result["latest_record"] = val

    if fetched_sql:
        fetched = _sqlite_query(db, fetched_sql)
        result["data_as_of"] = fetched
        try:
            stamp = datetime.fromisoformat(fetched.replace("Z", "+00:00"))
            if stamp.tzinfo is None:
                stamp = stamp.replace(tzinfo=timezone.utc)
            age = (datetime.now(timezone.utc) - stamp).total_seconds() / 60
            result["age_minutes"] = round(age, 1)
            result["status"] = "ok" if age < freshness_minutes else "warn"
        except (AttributeError, TypeError, ValueError):
            result.update(status="warn", message="No readable successful fetch timestamp")
            return result

    if age is not None and age >= freshness_minutes:
        result["message"] = f"stale — last update {age:.0f} min ago (threshold {freshness_minutes} min)"

    return result


def _check_ingestion(db: Path, *, finished_key: str, max_age_minutes: int) -> dict:
    """Use committed fetch metadata, not database mtime (unreliable under WAL)."""
    try:
        with read_connection(db, timeout=0.25) as conn:
            meta = dict(conn.execute("SELECT k, v FROM meta").fetchall())
        finished = meta.get(finished_key)
        stamp = datetime.fromisoformat(finished.replace("Z", "+00:00"))
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=timezone.utc)
        age = (datetime.now(timezone.utc) - stamp).total_seconds() / 60
        failed_value = meta.get("last_run_failed")
        failures = int(failed_value) if failed_value is not None else None
        run_status = meta.get("last_run_status")
        scope = meta.get("last_run_scope")
        incomplete = run_status in {"failed", "partial"} or scope == "subset"
        return {"status": "warn" if age > max_age_minutes or failures or incomplete else "ok",
                "run_status": run_status, "scope": scope,
                "stop_reason": meta.get("last_run_reason") or None,
                "last_run_unprocessed": meta.get("last_run_unprocessed", meta.get("last_run_unattempted")),
                "last_run_total": meta.get("last_run_total"),
                "last_run_deferred": meta.get("last_run_deferred"),
                "data_as_of": finished, "age_minutes": round(age, 1),
                "last_run_started": meta.get("last_run_started"),
                "last_run_success": meta.get("last_run_success", meta.get("last_run_ok_count")),
                "last_run_failed": failures}
    except (OSError, sqlite3.Error, ValueError, TypeError, AttributeError) as exc:
        return {"status": "warn", "message": f"Fetch metadata unavailable: {exc}"}


def _check_session(db: Path, latest_sql: str, sessions_db: Path, now: datetime | None = None) -> dict:
    """Compare the newest stored session with the last completed one.

    Foreign flow is recorded live, so its dates are the real trading days, holidays included.
    The source publishes a session around 06:12 the next morning; allow until 07:45.
    """
    now = (now or datetime.now(tz=VN_TZ)).astimezone(VN_TZ)
    before = now.date() if (now.hour, now.minute) >= (7, 45) else now.date() - timedelta(days=1)
    latest = _sqlite_query(db, latest_sql)
    expected = _sqlite_query(
        sessions_db, f"SELECT MAX(trading_date) FROM foreign_volume_minute WHERE trading_date < '{before.isoformat()}'")
    result = {"status": "ok", "latest_record": latest, "expected_session": expected}
    if not latest or (expected and str(latest)[:10] < expected):
        result.update(status="warn", message="latest completed session is missing")
    return result


def _check_quotes(now: datetime | None = None) -> dict:
    """Reference prices of stocks that do not trade depend on the regular full refresh."""
    if not VCIClient._refresh_thread_started or not VCIClient._is_trading_hours():
        return {"status": "ok", "message": "not refreshing now"}
    age = (time.monotonic() - VCIClient._last_bulk_success) / 60
    return {"status": "ok" if age < 15 else "warn", "age_minutes": round(age, 1)}


def _check_news_coverage(db: Path) -> dict:
    try:
        with read_connection(db, timeout=0.25) as conn:
            total, recent, latest = conn.execute("""
                SELECT COUNT(*),
                       COALESCE(SUM(julianday(last_fetched) >= julianday('now', '-2 days')), 0),
                       MAX(last_fetched)
                FROM fetch_meta
            """).fetchone()
        coverage = recent / total if total else 0
        return {"status": "ok" if coverage >= 0.9 else "warn",
                "data_as_of": latest, "symbol_tab_pairs": total,
                "successful_pairs_48h": recent, "coverage_48h_pct": round(coverage * 100, 1)}
    except (OSError, sqlite3.Error) as exc:
        return {"status": "warn", "message": f"News/events metadata unavailable: {exc}"}


def _check_pipeline_log() -> dict:
    log = _logs_dir() / "pipeline.log"
    age = _file_age_minutes(log)

    if not log.exists():
        return {"status": "warn", "message": "pipeline.log not found"}

    # Đọc 15 dòng cuối
    try:
        lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
        tail = "\n".join(lines[-15:]) if lines else ""
    except OSError:
        tail = ""

    last_success = "PIPELINE COMPLETED" in tail
    last_failed = "Stopping pipeline because" in tail or "exit code" in tail.lower()

    if last_success:
        status = "ok"
        msg = "Last run: SUCCESS"
    elif last_failed:
        status = "warn"
        msg = "Last run: FAILED (see tail)"
    else:
        status = "ok"
        msg = "Running or unknown state"

    return {
        "status": status,
        "last_modified": _file_mtime_iso(log),
        "age_minutes": age,
        "last_run_result": msg,
        "tail": tail,
    }


def _check_systemd_timer() -> dict:
    """Dùng systemctl để lấy thông tin timer (chỉ hoạt động trên Linux)."""
    timer_status = _run("systemctl is-active stock-fetch.timer 2>/dev/null")
    if not timer_status:
        # Không phải Linux / không có systemctl
        return {"status": "ok", "message": "systemctl not available (local env)"}

    next_trigger = _run(
        "systemctl list-timers stock-fetch.timer --no-pager 2>/dev/null "
        "| awk 'NR==2{print $1, $2, $3}'"
    )
    last_trigger = _run(
        "systemctl list-timers stock-fetch.timer --no-pager 2>/dev/null "
        "| awk 'NR==2{print $4, $5, $6}'"
    )
    service_result = _run("systemctl show stock-fetch.service --property=Result --value 2>/dev/null")

    status = "ok"
    if timer_status not in ("active", "waiting", ""):
        status = "warn"
    if service_result and service_result not in ("success", ""):
        status = "warn"

    return {
        "status": status,
        "timer": timer_status or "unknown",
        "last_trigger": last_trigger or "unknown",
        "next_trigger": next_trigger or "unknown",
        "last_service_result": service_result or "unknown",
    }


def _check_cron_screener_log() -> dict:
    log = _logs_dir() / "cron_screener.log"
    age = _file_age_minutes(log)
    if not log.exists():
        return {"status": "warn", "message": "cron_screener.log not found"}
    freshness_minutes = _screener_max_age()
    status = "ok" if (age is not None and age < freshness_minutes) else "warn"
    return {
        "status": status,
        "age_minutes": age,
        "last_modified": _file_mtime_iso(log),
        "freshness_minutes": freshness_minutes,
    }


def _check_cron_news_log() -> dict:
    log = _logs_dir() / "cron_vci_market_news.log"
    age = _file_age_minutes(log)
    if not log.exists():
        return {"status": "warn", "message": "cron_vci_market_news.log not found"}
    status = "ok" if (age is not None and age < news_freshness_minutes()) else "warn"
    return {"status": status, "age_minutes": age, "last_modified": _file_mtime_iso(log)}


# ─── Main route ───────────────────────────────────────────────────────────────

@health_bp.route("/health")
def health() -> tuple:
    fetch_dir = _fetch_sqlite_dir()

    checks = {
        "cache": {
            "status": "ok",
            **cache_stats(),
        },
        "latency": get_latency_metrics(top_n=15),
        "price_history": _check_sqlite_file(
            "price_history",
            fetch_dir / "vci_price_history.sqlite",
            freshness_minutes=_weekday_job_max_age(6, 25, 60, days=MORNINGS),
            freshness_sql="SELECT MAX(time) FROM stock_price_history",
            fetched_sql="SELECT v FROM meta WHERE k='last_run_finished'",
        ),
        "price_history_ingestion": _check_ingestion(
            fetch_dir / "vci_price_history.sqlite", finished_key="last_run_finished",
            max_age_minutes=_weekday_job_max_age(6, 25, 60, days=MORNINGS)),
        "adjusted_prices_ingestion": _check_ingestion(
            fetch_dir / "vci_adjusted_prices.sqlite", finished_key="last_run_finished",
            max_age_minutes=_weekday_job_max_age(6, 50, 60, days={5})),
        "price_session": _check_session(
            fetch_dir / "vci_price_history.sqlite", "SELECT MAX(time) FROM stock_price_history",
            fetch_dir / "vci_foreign.sqlite"),
        "index_session": _check_session(
            fetch_dir / "vci_index_history.sqlite",
            "SELECT MAX(tradingDate) FROM market_index_history WHERE symbol='VNINDEX'",
            fetch_dir / "vci_foreign.sqlite"),
        "quotes": _check_quotes(),
        "news_events_run": _check_ingestion(
            fetch_dir / "vci_news_events.sqlite", finished_key="last_run_finished", max_age_minutes=120),
        "financials_ingestion": _check_ingestion(
            fetch_dir / "vci_financials.sqlite", finished_key="last_run_at", max_age_minutes=48 * 60),
        "ratios_ingestion": _check_ingestion(
            fetch_dir / "vci_ratio_daily.sqlite", finished_key="last_run_finished",
            max_age_minutes=_weekday_job_max_age(6, 35, 120, days=MORNINGS)),
        "stats_ingestion": _check_ingestion(
            fetch_dir / "vci_stats_financial.sqlite", finished_key="last_run_finished",
            max_age_minutes=_weekday_job_max_age(16, 5, 180)),
        "technical_ingestion": _check_ingestion(
            fetch_dir / "vci_technical.sqlite", finished_key="last_run_finished",
            max_age_minutes=_weekday_job_max_age(16, 45, 60)),
        "pipeline_log": _check_pipeline_log(),
        "systemd_timer": _check_systemd_timer(),
        "index_history": _check_sqlite_file(
            "index_history",
            fetch_dir / "vci_index_history.sqlite",
            freshness_minutes=_weekday_job_max_age(6, 20, 60, days=MORNINGS),
            freshness_sql="SELECT MAX(tradingDate) FROM market_index_history WHERE symbol='VNINDEX'",
            fetched_sql="SELECT MAX(fetched_at) FROM market_index_history WHERE symbol='VNINDEX'",
        ),
        "screening": _check_sqlite_file(
            "screening",
            fetch_dir / "vci_screening.sqlite",
            freshness_minutes=_screener_max_age(),
            fetched_sql="SELECT v FROM meta WHERE k='last_run_utc'",
        ),
        "news_events_ingestion": _check_news_coverage(fetch_dir / "vci_news_events.sqlite"),
        "news": _check_sqlite_file(
            "news",
            fetch_dir / "vci_market_news.sqlite",
            freshness_minutes=news_freshness_minutes(),
            freshness_sql="SELECT MAX(update_date) FROM news_items",
            fetched_sql="SELECT value FROM news_meta WHERE key='last_fetch_utc'",
        ),
"cron_screener": _check_cron_screener_log(),
        "cron_news": _check_cron_news_log(),
    }

    overall = _overall(checks)
    http_code = 200 if overall == "ok" else 207

    payload = {
        "status": overall,
        "timestamp": datetime.now(tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "checks": checks,
    }

    return jsonify(payload), http_code


@health_bp.route("/cache/invalidate", methods=["POST"])
@health_bp.route("/api/cache/invalidate", methods=["POST"])
def invalidate_cache_namespaces() -> tuple:
    """Admin endpoint to invalidate cache namespaces without restarting workers."""
    token_required = (os.getenv("CACHE_ADMIN_TOKEN") or "").strip()
    if not token_required:
        return jsonify({
            "success": False,
            "error": "Cache invalidation token is not configured",
        }), 503

    token_given = (request.headers.get("X-Cache-Admin-Token") or "").strip()
    if token_given != token_required:
        return jsonify({"success": False, "error": "Forbidden"}), 403

    payload = request.get_json(silent=True) or {}
    requested_namespaces = payload.get("namespaces")

    if requested_namespaces is None:
        requested_namespaces = ["stock_routes", "source_priority", "decorator"]
    if not isinstance(requested_namespaces, list):
        return jsonify({"success": False, "error": "'namespaces' must be a list"}), 400

    namespaces = [str(ns).strip() for ns in requested_namespaces if str(ns).strip()]
    if not namespaces:
        return jsonify({"success": False, "error": "No valid namespaces provided"}), 400

    result = cache_invalidate_namespaces(namespaces)
    return jsonify({
        "success": True,
        "namespaces": namespaces,
        "removed": result,
    }), 200

# Also register at /api/health so nginx /v1/valuation/health works
health_bp.add_url_rule("/api/health", endpoint="api_health", view_func=health)


@health_bp.route("/api/db/stats")
def api_db_stats():
    """Return high-level statistics about VCI SQLite sources."""
    cache_key = "db_stats"
    cached = _cache_get(cache_key)
    if cached is not None:
        return jsonify(cached)

    try:
        screening_path = db_file("screening")
        stats: dict = {}
        with sqlite3.connect(screening_path) as conn:
            row = conn.execute("SELECT COUNT(DISTINCT ticker) FROM screening_data").fetchone()
            stats["symbols_count"] = row[0] if row else 0
            row = conn.execute("SELECT MAX(fetched_at) FROM screening_data").fetchone()
            stats["screening_updated_at"] = row[0] if row else None
        stats["generated_at"] = datetime.utcnow().isoformat() + "Z"
        _cache_set(cache_key, stats)
        return jsonify(stats)
    except Exception as exc:
        logger.error(f"GET /db/stats error: {exc}")
        return jsonify({"error": str(exc)}), 500
