#!/usr/bin/env python3
"""
Generate AI analysis for new quarterly financial reports.

Run after vci_financials.py to analyze newly added tickers.

Usage:
    python scripts/ai_analysis.py
    python scripts/ai_analysis.py --ticker VNM
    python scripts/ai_analysis.py --limit 20 --dry-run
"""
from __future__ import annotations

import argparse
import json
import logging
import re
import os
import sqlite3
import subprocess
import sys
import time
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SQLITE_DIR = ROOT / "data" / "sqlite"
sys.path.insert(0, str(ROOT))
logger = logging.getLogger(__name__)

from dotenv import load_dotenv
load_dotenv(ROOT / ".env")

from backend.services.ai_prompts import build_news_prompt
from backend.services.stock_news import MATERIAL, financial_snapshot, parse_thesis, refresh_needed
from backend.services.ai_providers import generate
from backend.services.ai_providers import ProvidersUnavailableError
from backend.db import db_file
from backend.services.technicals import query_technical_snapshot

FINANCIALS_DB = os.environ.get(
    "VCI_FINANCIAL_STATEMENT_DB_PATH",
    str(SQLITE_DIR / "vci_financials.sqlite"),
)
SCREENING_DB = str(SQLITE_DIR / "vci_screening.sqlite")
COMPANY_DB = os.environ.get(
    "VCI_COMPANY_DB_PATH",
    str(SQLITE_DIR / "vci_company.sqlite"),
)
CACHE_DB = os.environ.get(
    "VALUATION_CACHE_DB_PATH",
    str(SQLITE_DIR / "valuation_cache.sqlite"),
)

MARKET_NEWS_DB = os.environ.get(
    "VCI_MARKET_NEWS_DB_PATH",
    str(SQLITE_DIR / "vci_market_news.sqlite"),
)
STATS_FINANCIAL_DB = os.environ.get(
    "VCI_STATS_FINANCIAL_DB_PATH",
    str(SQLITE_DIR / "vci_stats_financial.sqlite"),
)

LISTED_EXCHANGES = ("HSX", "HNX", "UPCOM")
RATE_LIMIT_DELAY = 4.0  # seconds between non-Groq API calls
GROQ_RATE_LIMIT_DELAY = float(os.environ.get("GROQ_RATE_LIMIT_DELAY", "15"))
NEWS_GROQ_MODELS = tuple(m.strip() for m in os.getenv(
    "AI_NEWS_GROQ_MODELS", "openai/gpt-oss-120b,openai/gpt-oss-20b"
).split(",") if m.strip())
NEWS_REFRESH_THRESHOLD = 3  # re-analyze if this many new news items since last analysis
PRICE_MOVE_REFRESH_THRESHOLD = float(os.environ.get("AI_NEWS_PRICE_MOVE_THRESHOLD", "5"))
PRICE_MOVE_COOLDOWN_HOURS = int(os.environ.get("AI_NEWS_PRICE_MOVE_COOLDOWN_HOURS", "24"))


def detect_current_quarter(fin: sqlite3.Connection) -> tuple[int, int]:
    row = fin.execute(
        """
        SELECT year_report, quarter_report
        FROM income_statement
        WHERE quarter_report != 0
        GROUP BY year_report, quarter_report
        HAVING COUNT(DISTINCT ticker) > 10
        ORDER BY year_report DESC, quarter_report DESC
        LIMIT 1
        """
    ).fetchone()
    if not row:
        raise RuntimeError("No quarterly data found in income_statement")
    return int(row[0]), int(row[1])


def detect_latest_ticker_period(fin: sqlite3.Connection, ticker: str) -> tuple[int, int] | None:
    """Use the latest reported quarter for a targeted ticker refresh."""
    row = fin.execute(
        """SELECT year_report, quarter_report FROM income_statement
           WHERE ticker=? AND quarter_report != 0
           GROUP BY year_report, quarter_report
           ORDER BY year_report DESC, quarter_report DESC LIMIT 1""",
        (ticker,),
    ).fetchone()
    return (int(row[0]), int(row[1])) if row else None


def get_listed_tickers(scr: sqlite3.Connection) -> set[str]:
    rows = scr.execute(
        "SELECT ticker FROM screening_data WHERE exchange IN ('HSX', 'HNX', 'UPCOM')"
    ).fetchall()
    return {row[0] for row in rows}


def company_news_quarter(items: list[dict]) -> tuple[int, int] | None:
    for item in items:
        try:
            day = datetime.fromisoformat(item['date'])
        except (TypeError, ValueError):
            continue
        return day.year, (day.month - 1) // 3 + 1
    return None


def company_mentioned(ticker: str, names: tuple, title: str, summary: str) -> bool:
    # The news feed prepends even incorrect ticker tags to otherwise unrelated headlines.
    title = re.sub(rf"^\s*{re.escape(ticker)}\s*:\s*", "", title, flags=re.I)
    text = f"{title} {summary}".casefold()
    if re.search(rf"\b(?:hose|hsx|hnx|upcom|mã (?:ck|chứng khoán|cổ phiếu))\s*[:\-]?\s*{re.escape(ticker.casefold())}\b", text):
        return True
    if re.search(rf"(?<!\w)\({re.escape(ticker)}\)(?!\w)", title + " " + summary):
        return True
    for name in names:
        if not name:
            continue
        name = name.casefold().strip()
        stripped = re.sub(r"^(?:công ty cổ phần|ctcp)\s+", "", name)
        if len(stripped) >= 4 and stripped != ticker.casefold():
            name = stripped
        if len(name) >= 4 and name != ticker.casefold() and re.search(rf"(?<!\w){re.escape(name)}(?!\w)", text):
            return True
    return False


def get_last_analysis(cache: sqlite3.Connection, ticker: str, year: int, q: int) -> str | None:
    """Return generated_at ISO string if analysis exists, else None."""
    row = cache.execute(
        "SELECT generated_at FROM ai_financial_analysis WHERE ticker=? AND year_report=? AND quarter_report=?",
        (ticker, year, q),
    ).fetchone()
    return row[0] if row else None


def count_new_news(news_conn: sqlite3.Connection, ticker: str, since_iso: str = "") -> int:
    """Count recent news that arrived after this ticker's last analysis.

    The news source currently exposes dates rather than timestamps. Comparing
    calendar dates prevents a stock with the same three headlines from being
    re-analysed every day while still picking it up after genuinely newer news.
    """
    if since_iso:
        row = news_conn.execute(
            """SELECT COUNT(*) FROM news_items
               WHERE ticker=?
                 AND update_date >= date('now', '-14 days')
                 AND date(update_date) > date(?)""",
            (ticker, since_iso),
        ).fetchone()
    else:
        row = news_conn.execute(
            "SELECT COUNT(*) FROM news_items WHERE ticker=? AND update_date >= date('now', '-14 days')",
            (ticker,),
        ).fetchone()
    return int(row[0]) if row else 0


def has_any_company_news(news_conn: sqlite3.Connection, ticker: str) -> bool:
    """Return whether the local news store has at least one company item."""
    row = news_conn.execute(
        "SELECT 1 FROM news_items WHERE ticker=? LIMIT 1", (ticker,)
    ).fetchone()
    return row is not None


def has_strong_price_move(scr: sqlite3.Connection, ticker: str) -> bool:
    """Use the latest daily move from screening data as a refresh signal."""
    row = scr.execute(
        "SELECT dailyPriceChangePercent FROM screening_data WHERE ticker=?", (ticker,)
    ).fetchone()
    return bool(row and row[0] is not None and abs(float(row[0])) >= PRICE_MOVE_REFRESH_THRESHOLD)


def outside_price_move_cooldown(generated_at: str | None) -> bool:
    """Avoid repeatedly re-running an unchanged limit-up/limit-down signal."""
    if not generated_at:
        return True
    try:
        generated = datetime.fromisoformat(generated_at.replace("Z", "+00:00"))
    except ValueError:
        return True
    return datetime.now(timezone.utc) - generated >= timedelta(hours=PRICE_MOVE_COOLDOWN_HOURS)


def fetch_recent_news(news_conn: sqlite3.Connection, ticker: str, names: tuple, limit: int = 8) -> list[dict]:
    """Return list of recent news dicts {id, title, summary, sentiment, date, source} for ticker."""
    rows = news_conn.execute(
        """SELECT news_title, news_short_content, sentiment, update_date, news_from_name, news_source_link
           FROM news_items WHERE ticker=? AND date(update_date) BETWEEN date('now','-90 days') AND date('now')
           ORDER BY update_date DESC, id DESC LIMIT ?""",
        (ticker, limit * 5),
    ).fetchall()
    rows = [row for row in rows if row[0] and company_mentioned(ticker, names, row[0], row[1] or "")][:limit]
    return [
        {
            "id": i,
            "title": row[0] or "",
            "summary": row[1] or "",
            "sentiment": row[2] or "",
            "date": (row[3] or "")[:10],
            "source": row[4] or "Vietcap",
            "url": row[5],
        }
        for i, row in enumerate(rows)
        if row[0]
    ]


def fetch_disclosures(conn: sqlite3.Connection, ticker: str, names: tuple) -> list[dict]:
    """Use dated corporate notices whose structured issuer matches the security master."""
    issuer_names = {name.casefold().strip() for name in names if name}
    rows = conn.execute(
        """SELECT public_date, json_extract(raw_json, '$.eventTitleVi'),
                  json_extract(raw_json, '$.organNameVi'), json_extract(raw_json, '$.organNameEn')
           FROM items
           WHERE symbol=? AND tab IN ('agm','dividend','insider','other')
             AND public_date BETWEEN date('now','-1 year') AND date('now')
             AND json_valid(raw_json) AND json_extract(raw_json,'$.ticker')=?
           ORDER BY public_date DESC, id DESC LIMIT 60""",
        (ticker, ticker),
    )
    items = []
    seen = set()
    for date, title, vi_name, en_name in rows:
        if not title or (date, title) in seen:
            continue
        if not any(name and name.casefold().strip() in issuer_names for name in (vi_name, en_name)):
            continue
        seen.add((date, title))
        items.append({"id": len(items), "date": date, "title": title, "source": "Vietcap", "is_disclosure": True})
        if len(items) == 12:
            break
    return items


def fetch_stock_data(
    fin: sqlite3.Connection, ticker: str, year: int, q: int
) -> dict | None:
    """Return key financial metrics for a ticker in the given quarter."""
    cur = fin.execute(
        "SELECT isa1, isa22, isa5 FROM income_statement WHERE ticker=? AND year_report=? AND quarter_report=?",
        (ticker, year, q),
    ).fetchone()
    if not cur or cur[0] is None:
        return None

    revenue, net_profit, gross_profit = cur[0], cur[1], cur[2]

    # YoY (same quarter last year)
    yoy = fin.execute(
        "SELECT isa1, isa22 FROM income_statement WHERE ticker=? AND year_report=? AND quarter_report=?",
        (ticker, year - 1, q),
    ).fetchone()

    # QoQ (previous quarter)
    pq_year, pq_q = (year - 1, 4) if q == 1 else (year, q - 1)
    qoq = fin.execute(
        "SELECT isa1, isa22 FROM income_statement WHERE ticker=? AND year_report=? AND quarter_report=?",
        (ticker, pq_year, pq_q),
    ).fetchone()

    def growth(cur_val: float, prev_val: float | None) -> float:
        if not prev_val or prev_val == 0:
            return 0.0
        return (cur_val - prev_val) / abs(prev_val) * 100

    gross_margin = (gross_profit / revenue * 100) if revenue and gross_profit else None

    return {
        "revenue": revenue,
        "net_profit": net_profit,
        "revenue_yoy": growth(revenue, yoy[0] if yoy else None),
        "revenue_qoq": growth(revenue, qoq[0] if qoq else None),
        "profit_yoy": growth(net_profit, yoy[1] if yoy else None),
        "profit_qoq": growth(net_profit, qoq[1] if qoq else None),
        "gross_margin": gross_margin,
    }


def fetch_pe_pb_averages(stats_conn: sqlite3.Connection, ticker: str) -> dict:
    """Return PE/PB 2-year and 5-year averages + ROE avg + dividend yield avg from stats_financial_history."""
    rows_2yr = stats_conn.execute(
        """SELECT pe, pb FROM (
               SELECT pe, pb FROM stats_financial_history
               WHERE ticker=? AND pe>0 AND pb>0
               ORDER BY year_report DESC, quarter_report DESC LIMIT 8
           )""",
        (ticker,),
    ).fetchall()
    rows_5yr = stats_conn.execute(
        """SELECT pe, pb, roe, dividend_yield FROM (
               SELECT pe, pb, roe, dividend_yield FROM stats_financial_history
               WHERE ticker=? AND pe>0 AND pb>0
               ORDER BY year_report DESC, quarter_report DESC LIMIT 20
           )""",
        (ticker,),
    ).fetchall()

    def avg(vals):
        vs = [v for v in vals if v is not None]
        return round(sum(vs) / len(vs), 2) if vs else None

    pe_2yr = avg([row[0] for row in rows_2yr])
    pb_2yr = avg([row[1] for row in rows_2yr])
    pe_5yr = avg([row[0] for row in rows_5yr])
    pb_5yr = avg([row[1] for row in rows_5yr])
    roe_raw = avg([row[2] for row in rows_5yr if row[2]])
    div_raw = avg([row[3] for row in rows_5yr if row[3]])
    # DB stores as decimals (0.23 = 23%) — convert to %
    roe_avg = round(roe_raw * 100, 1) if roe_raw else None
    div_avg = round(div_raw * 100, 1) if div_raw else None

    return {
        "pe_2yr_avg": pe_2yr,
        "pb_2yr_avg": pb_2yr,
        "pe_5yr_avg": pe_5yr,
        "pb_5yr_avg": pb_5yr,
        "roe_avg": roe_avg,
        "dividend_yield_avg": div_avg,
    }


def fetch_sector_averages(scr_conn: sqlite3.Connection, stats_conn: sqlite3.Connection, ticker: str) -> dict:
    """Return sector-median PE/PB for the ticker's ICB Level-2 sector."""
    row = scr_conn.execute(
        "SELECT icbCodeLv2 FROM screening_data WHERE ticker=?", (ticker,)
    ).fetchone()
    if not row or not row[0]:
        return {"pe_sector": None, "pb_sector": None}
    icb2 = str(row[0])

    peers = scr_conn.execute(
        "SELECT ticker FROM screening_data WHERE icbCodeLv2=? AND ticker!=?",
        (icb2, ticker),
    ).fetchall()
    peer_tickers = [r[0] for r in peers]
    if not peer_tickers:
        return {"pe_sector": None, "pb_sector": None}

    placeholders = ",".join("?" * len(peer_tickers))
    agg = stats_conn.execute(
        f"""SELECT AVG(pe), AVG(pb) FROM (
                SELECT ticker, pe, pb, MAX(year_report*10+quarter_report) AS latest
                FROM stats_financial_history
                WHERE ticker IN ({placeholders}) AND pe>0 AND pe<50 AND pb>0
                GROUP BY ticker
            )""",
        peer_tickers,
    ).fetchone()
    if not agg:
        return {"pe_sector": None, "pb_sector": None}
    return {
        "pe_sector": round(agg[0], 2) if agg[0] else None,
        "pb_sector": round(agg[1], 2) if agg[1] else None,
    }


def fetch_market_context(scr_conn: sqlite3.Connection, cmp_conn: sqlite3.Connection, ticker: str) -> dict:
    """Return current_price, target_price, pe_ttm, pb_ttm from screening + company DBs."""
    scr = scr_conn.execute(
        "SELECT marketPrice, ttmPe, ttmPb, ttmRoe FROM screening_data WHERE ticker=?",
        (ticker,),
    ).fetchone()
    cmp = cmp_conn.execute(
        "SELECT target_price FROM companies WHERE ticker=?", (ticker,)
    ).fetchone()

    current_price = scr[0] if scr else None
    pe_ttm = scr[1] if scr else None
    pb_ttm = scr[2] if scr else None
    roe_ttm = scr[3] if scr else None
    target_price = cmp[0] if cmp else None

    action = None
    upside_pct = None
    if target_price and current_price and current_price > 0:
        upside_pct = round((target_price - current_price) / current_price * 100, 1)
        if upside_pct >= 20:
            action = "Mua"
        elif upside_pct >= 10:
            action = "Tích lũy"
        elif upside_pct >= 0:
            action = "Theo dõi"
        else:
            action = "Giảm tỷ trọng"

    return {
        "current_price": current_price,
        "target_price": target_price,
        "pe_ttm": round(pe_ttm, 2) if pe_ttm else None,
        "pb_ttm": round(pb_ttm, 2) if pb_ttm else None,
        "roe_ttm": round(roe_ttm, 1) if roe_ttm else None,
        "recommendation_action": action,
        "upside_pct": upside_pct,
    }


def fetch_technical_summary(ticker: str) -> dict:
    """Return MA rating, oscillator rating, and top MA values for support/resistance context."""
    tech_db = db_file("technical")
    snapshot = query_technical_snapshot(tech_db, ticker, "ONE_DAY")
    if not snapshot or not snapshot.get("success"):
        return {}

    data = snapshot.get("data") or {}

    ma_gauge = (data.get("gaugeMovingAverage") or {}).get("rating", "")
    osc_gauge = (data.get("gaugeOscillator") or {}).get("rating", "")

    ma_values: dict[str, float] = {}
    for item in data.get("movingAverages") or []:
        if item.get("name") in ("sma50", "sma100", "sma200", "ema50", "ema200"):
            if item.get("value"):
                ma_values[item["name"]] = round(float(item["value"]), 0)

    rating_map = {
        "VERY_BAD": "Bán mạnh", "BAD": "Bán", "NEUTRAL": "Trung tính",
        "GOOD": "Mua", "VERY_GOOD": "Mua mạnh",
    }

    return {
        "ma_rating": rating_map.get(ma_gauge, ma_gauge),
        "osc_rating": rating_map.get(osc_gauge, osc_gauge),
        "ma_values": ma_values,
        "support": (data.get("pivot") or {}).get("support1"),
        "resistance": (data.get("pivot") or {}).get("resistance1"),
        "session_date": data.get("sessionDate"),
    }


def fetch_forecast_years(cache_conn: sqlite3.Connection, ticker: str) -> list[dict]:
    """Return year rows from vci_financial_data_years, newest 6 rows (actuals + forecasts)."""
    try:
        rows = cache_conn.execute(
            """SELECT year, is_forecast, revenue_growth, profit_growth, pe, pb, roe, eps, dividend_yield
               FROM vci_financial_data_years WHERE ticker=?
               ORDER BY year DESC LIMIT 6""",
            (ticker,),
        ).fetchall()
    except sqlite3.OperationalError:
        return []  # Table not yet created
    return [
        {
            "year": row[0],
            "is_forecast": bool(row[1]),
            "revenue_growth": row[2],
            "profit_growth": row[3],
            "pe": row[4],
            "pb": row[5],
            "roe": row[6],
            "eps": row[7],
            "dividend_yield": row[8],
        }
        for row in reversed(rows)  # chronological order
    ]


def build_rule_based_analysis(
    ticker: str,
    name: str,
    sector: str,
    market_ctx: dict,
    pe_pb_avgs: dict,
    sector_avgs: dict,
    tech: dict,
    valuation_models: dict | None,
    forecast_years: list[dict],
) -> tuple[str, str]:
    """Generate analysis_json + news_json deterministically — no LLM call.

    Returns (analysis_json_str, news_json_str) using the same schema as AI output.
    news_json is the empty-news sentinel so AiInsightCard hides the news zone.
    """
    import json as _json

    pe_ttm = market_ctx.get("pe_ttm")
    pb_ttm = market_ctx.get("pb_ttm")
    roe_ttm = market_ctx.get("roe_ttm")
    current_price = market_ctx.get("current_price")
    target_price = market_ctx.get("target_price")
    upside_pct = market_ctx.get("upside_pct")
    recommendation = market_ctx.get("recommendation_action") or "Theo dõi"

    pe_2yr = pe_pb_avgs.get("pe_2yr_avg")
    pe_5yr = pe_pb_avgs.get("pe_5yr_avg")
    pb_2yr = pe_pb_avgs.get("pb_2yr_avg")
    pb_5yr = pe_pb_avgs.get("pb_5yr_avg")
    pe_sector = sector_avgs.get("pe_sector")
    pb_sector = sector_avgs.get("pb_sector")

    def _assess(ttm: float | None, hist: float | None, sect: float | None) -> str:
        if ttm is None:
            return "hợp lý"
        refs = [row for row in (hist, sect) if row]
        if not refs:
            return "hợp lý"
        avg_ref = sum(refs) / len(refs)
        if ttm < avg_ref * 0.85:
            return "rẻ"
        if ttm > avg_ref * 1.15:
            return "đắt"
        return "hợp lý"

    pe_assessment = _assess(pe_ttm, pe_2yr, pe_sector)
    pb_assessment = _assess(pb_ttm, pb_2yr, pb_sector)

    pe_str = f"P/E {pe_ttm:.1f}x" if pe_ttm else "P/E N/A"
    hist_str = f"TB2yr {pe_2yr:.1f}x" if pe_2yr else ""
    sect_str = f"ngành {pe_sector:.1f}x" if pe_sector else ""
    refs_str = " và ".join(filter(None, [hist_str, sect_str])) or "mức tham chiếu"
    roe_str = f" ROE đạt {roe_ttm:.1f}%." if roe_ttm else "."
    valuation_summary = (
        f"{name} giao dịch ở {pe_str}, {pe_assessment} so với {refs_str}.{roe_str}"
    )

    if valuation_models and target_price and current_price and current_price > 0:
        if upside_pct is not None:
            model_consensus = (
                f"Các mô hình định giá hội tụ quanh {target_price:,.0f}đ "
                f"(upside {upside_pct:+.1f}%)."
            )
        else:
            model_consensus = f"Target price {target_price:,.0f}đ từ tổng hợp các mô hình."
    else:
        model_consensus = "Chưa đủ dữ liệu để tổng hợp mô hình định giá."

    buy_ratings = {"Mua mạnh", "Mua"}
    sell_ratings = {"Bán mạnh", "Bán"}
    ma_r = tech.get("ma_rating", "")
    osc_r = tech.get("osc_rating", "")
    if ma_r in buy_ratings and osc_r in buy_ratings:
        signal = "Tích cực"
    elif ma_r in sell_ratings and osc_r in sell_ratings:
        signal = "Tiêu cực"
    elif ma_r in buy_ratings or osc_r in buy_ratings:
        signal = "Tích cực"
    elif ma_r in sell_ratings or osc_r in sell_ratings:
        signal = "Tiêu cực"
    else:
        signal = "Trung tính"

    trend_map = {
        "Tích cực": "Xu hướng tăng, chỉ báo kỹ thuật tích cực.",
        "Tiêu cực": "Xu hướng giảm, chỉ báo kỹ thuật tiêu cực.",
        "Trung tính": "Xu hướng trung tính, chưa rõ chiều.",
    }
    trend = trend_map[signal]

    support = tech.get("support")
    resistance = tech.get("resistance")

    if signal == "Tích cực" and pe_assessment in ("rẻ", "hợp lý"):
        timing = "Ngay bây giờ"
    elif pe_assessment == "rẻ":
        timing = "Chờ xác nhận"
    else:
        timing = "Chờ pullback"

    valuation_obj = {
        "valuation_summary": valuation_summary,
        "pe_assessment": pe_assessment,
        "pb_assessment": pb_assessment,
        "model_consensus": model_consensus,
        "target_price": int(target_price) if target_price else None,
        "target_rationale": "Tổng hợp các mô hình FCFE/FCFF/PE/PB/Graham.",
        "recommendation": recommendation,
        "upside_pct": upside_pct,
        "timing": timing,
        "technical": {
            "trend": trend if ma_r or osc_r else None,
            "support": int(support) if support else None,
            "resistance": int(resistance) if resistance else None,
            "signal": signal if ma_r or osc_r else None,
            "session_date": tech.get("session_date"),
        },
        "valuation_table": {
            "pe_ttm": pe_ttm,
            "pe_2yr_avg": pe_2yr,
            "pe_5yr_avg": pe_5yr,
            "pe_sector": pe_sector,
            "pb_ttm": pb_ttm,
            "pb_2yr_avg": pb_2yr,
            "pb_5yr_avg": pb_5yr,
            "pb_sector": pb_sector,
            "pe_commentary": f"P/E TTM {pe_assessment} so với lịch sử và ngành.",
            "pb_commentary": f"P/B TTM {pb_assessment} so với lịch sử và ngành.",
        },
    }

    news_obj = {
        "overall_sentiment": "mixed",
        "summary": "Chưa có tin tức gần đây.",
        "bull_case": [],
        "bear_case": [],
        "key_events": [],
        "watch_out": "Chờ cập nhật thêm tin tức.",
    }

    return (
        _json.dumps(valuation_obj, ensure_ascii=False),
        _json.dumps(news_obj, ensure_ascii=False),
    )


def save_analysis(
    cache: sqlite3.Connection,
    ticker: str,
    year: int,
    q: int,
    combined_raw: str,
    model: str,
    items: list[dict],
    financials: dict,
) -> tuple[dict[str, Any], dict[str, Any]]:
    news_part = parse_thesis(combined_raw, items, financials)
    news_part["seen_news"] = [[item["date"], item["title"]] for item in items]
    news_json = json.dumps(news_part, ensure_ascii=False)
    cache.execute(
        """
        INSERT INTO ai_financial_analysis
            (ticker, year_report, quarter_report, analysis_vi, analysis_json, news_json, model, generated_at)
        VALUES (?, ?, ?, ?, '{}', ?, ?, ?)
        ON CONFLICT(ticker, year_report, quarter_report) DO UPDATE SET
            analysis_vi=excluded.analysis_vi, news_json=excluded.news_json,
            model=excluded.model, generated_at=excluded.generated_at
        """,
        (ticker, year, q, news_part["summary"], news_json, model, datetime.now(timezone.utc).isoformat()),
    )
    cache.commit()
    return {}, news_part


def build_telegram_message(
    ticker: str,
    name: str,
    quarter_label: str,
    news_thesis: dict[str, Any],
) -> str:
    """Build a Telegram notification for AI news analysis only."""
    sentiment = {
        "bullish": "Tích cực",
        "bearish": "Tiêu cực",
        "mixed": "Trung lập",
    }.get(str(news_thesis.get("overall_sentiment") or "mixed"), "Trung lập")
    news_summary = str(news_thesis.get("summary") or "")
    bullish = news_thesis.get("bull_case") or []
    bearish = news_thesis.get("bear_case") or []

    lines = [
        "📰 Phân tích tin tức AI hoàn tất",
        f"{ticker} — {name}",
        f"Kỳ dữ liệu: {quarter_label}",
        f"Tâm lý tin tức: {sentiment}",
    ]
    if news_summary:
        lines.append(f"Luận điểm: {news_summary}")
    if isinstance(bullish, list) and bullish:
        first_bull = bullish[0].get("point") if isinstance(bullish[0], dict) else None
        if first_bull:
            lines.append(f"Tích cực: {first_bull}")
    if isinstance(bearish, list) and bearish:
        first_bear = bearish[0].get("point") if isinstance(bearish[0], dict) else None
        if first_bear:
            lines.append(f"Rủi ro: {first_bear}")
    lines.extend([
        f"Xem chi tiết: https://stock.quanganh.org/stock/{ticker}",
    ])
    return "\n".join(lines)


def notify_telegram(message: str) -> None:
    """Send through the existing Telegram sender without exposing credentials."""
    sender = ROOT / "scripts" / "send_telegram_message.sh"
    if not sender.is_file():
        print("  [telegram] sender script not found; skipped")
        return
    try:
        result = subprocess.run(
            [str(sender), "--message", message],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        if result.returncode == 0:
            print("  [telegram] AI result sent")
        else:
            detail = (result.stderr or result.stdout).strip()
            print(f"  [telegram] notification failed: {detail or 'unknown error'}")
    except (OSError, subprocess.SubprocessError) as exc:
        print(f"  [telegram] notification failed: {exc}")


def run(
    tickers_override: list[str] | None,
    limit: int,
    dry_run: bool,
    regen_missing: bool = False,
    force_news_refresh: bool = False,
    refresh_on_signals: bool = False,
    retry_ai_fallbacks: bool = False,
    notify_telegram_results: bool | None = None,
) -> None:
    fin = sqlite3.connect(f"file:{FINANCIALS_DB}?mode=ro", uri=True)
    scr = sqlite3.connect(f"file:{SCREENING_DB}?mode=ro", uri=True)
    cmp = sqlite3.connect(f"file:{COMPANY_DB}?mode=ro", uri=True)
    cache = sqlite3.connect(CACHE_DB)
    news_conn = sqlite3.connect(f"file:{MARKET_NEWS_DB}?mode=ro", uri=True) if MARKET_NEWS_DB else None
    disclosures_path = db_file("news_events")
    disclosures_conn = (
        sqlite3.connect(f"file:{disclosures_path}?mode=ro", uri=True)
        if Path(disclosures_path).is_file() else None
    )
    stats_conn = sqlite3.connect(f"file:{STATS_FINANCIAL_DB}?mode=ro", uri=True)

    year, q = detect_current_quarter(fin)
    quarter_label = f"Q{q}.{year}"
    print(f"Current quarter: {quarter_label}")

    # A targeted run (for example, --ticker PNJ) is a deliberate request for
    # one result, so notify by default. Batch refreshes stay quiet unless the
    # caller explicitly opts in, preventing hundreds of Telegram messages.
    if notify_telegram_results is None:
        notify_telegram_results = bool(tickers_override)

    listed_tickers = get_listed_tickers(scr)
    names = {row[0]: row[1:] for row in cmp.execute(
        "SELECT ticker, short_name, organ_name, en_organ_name FROM companies"
    )}
    names.update({row[0]: row[1:] for row in scr.execute(
        "SELECT ticker, viOrganShortName, viOrganName, enOrganName FROM screening_data"
    )})
    selected = {}
    priority = {}

    def news_for(symbol: str) -> list[dict]:
        if symbol in selected:
            return selected[symbol]
        issuer_names = names.get(symbol, ())
        articles = fetch_recent_news(news_conn, symbol, issuer_names, limit=12) if news_conn else []
        notices = fetch_disclosures(disclosures_conn, symbol, issuer_names) if disclosures_conn else []
        if disclosures_conn:
            for day, title, link in disclosures_conn.execute(
                """SELECT public_date, json_extract(raw_json,'$.newsTitle'),
                          json_extract(raw_json,'$.newsSourceLink') FROM items
                   WHERE symbol=? AND tab='news' AND json_valid(raw_json)
                   AND public_date BETWEEN date('now','-90 days') AND date('now')
                   ORDER BY public_date DESC,id DESC LIMIT 12""", (symbol,)
            ):
                if title and title.startswith(symbol + ":"):
                    notices.append(dict(date=day[:10], title=title, source="Vietcap", url=link))
        unique = {}
        for item in sorted(articles + notices, key=lambda row: row["date"], reverse=True):
            if item["date"] < (datetime.now(timezone.utc) - timedelta(days=90)).date().isoformat():
                continue
            if item["date"] == "2026-10-20" and "HNX" in item["title"] and "sàn" in item["title"]:
                continue
            key = " ".join(item["title"].casefold().split())
            unique.setdefault(key, dict(item, id=len(unique)))
        selected[symbol] = list(unique.values())[:12]
        return selected[symbol]

    if tickers_override:
        candidates = [t for t in tickers_override if t in listed_tickers]
    elif retry_ai_fallbacks:
        rows = cache.execute(
            """
            WITH ranked AS (
                SELECT ticker, model,
                       ROW_NUMBER() OVER (
                           PARTITION BY ticker
                           ORDER BY year_report DESC, quarter_report DESC, generated_at DESC
                       ) AS row_number
                FROM ai_financial_analysis
            )
            SELECT ticker
            FROM ranked
            WHERE row_number = 1
              AND model IN ('rule-based-fallback', 'rule-based-deferred')
            """
        ).fetchall()
        candidates = sorted(t for (t,) in rows if t in listed_tickers)
    elif force_news_refresh or refresh_on_signals:
        # A news refresh must cover every listed stock, not only the subset
        # that has already reported the latest market-wide quarter.
        candidates = sorted(listed_tickers)
    else:
        rows = fin.execute(
            "SELECT DISTINCT ticker FROM income_statement WHERE year_report=? AND quarter_report=?",
            (year, q),
        ).fetchall()
        candidates = sorted(r[0] for r in rows if r[0] in listed_tickers)

    # Separate into new (never analyzed), refresh (news threshold), and regen (missing news_json)
    new_tickers = []
    refresh_tickers = []
    regen_tickers = []
    for t in candidates:
        last_at = get_last_analysis(cache, t, year, q)
        # Only analyze companies for which the platform has actual news; this
        # prevents an LLM from fabricating an investment thesis for no-news names.
        if retry_ai_fallbacks or tickers_override:
            refresh_tickers.append(t)
            continue
        if force_news_refresh:
            # Initial backfill must leave every listed ticker with an insight
            # record. Tickers without company news take the deterministic path
            # below, while tickers with news receive an OpenRouter analysis.
            refresh_tickers.append(t)
            continue
        if refresh_on_signals:
            items = news_for(t)
            if not items:
                continue
            ticker_period = detect_latest_ticker_period(fin, t) or company_news_quarter(items)
            if not ticker_period:
                continue
            row = cache.execute(
                "SELECT generated_at, news_json FROM ai_financial_analysis WHERE ticker=? "
                "AND year_report=? AND quarter_report=?", (t, *ticker_period)
            ).fetchone()
            last_at = row[0] if row else None
            try:
                previous = json.loads(row[1] or "{}") if row else {}
                news_triggered = bool(last_at and refresh_needed(
                    previous, items, last_at, datetime.now(timezone.utc).date()
                ))
            except (ValueError, TypeError, KeyError, AttributeError):
                news_triggered = True
            price_triggered = has_strong_price_move(scr, t) and outside_price_move_cooldown(last_at)
            if last_at is None or news_triggered or price_triggered:
                priority[t] = (
                    last_at is not None,
                    not any(MATERIAL.search(i["title"]) for i in items if not last_at or i["date"] >= last_at[:10]),
                    last_at or "",
                    t,
                )
                refresh_tickers.append(t)
            continue
        if last_at is None:
            new_tickers.append(t)
        else:
            # Check if this ticker needs the new split format (missing news_json)
            has_news_json = cache.execute(
                "SELECT news_json FROM ai_financial_analysis WHERE ticker=? AND year_report=? AND quarter_report=?",
                (t, year, q),
            ).fetchone()
            if regen_missing and (not has_news_json or not has_news_json[0]):
                regen_tickers.append(t)
            elif news_conn and count_new_news(news_conn, t, last_at) >= NEWS_REFRESH_THRESHOLD:
                refresh_tickers.append(t)

    pending = sorted(new_tickers) + sorted(refresh_tickers) + sorted(regen_tickers)
    print(
        f"Pending: {len(new_tickers)} new + {len(refresh_tickers)} news-refresh "
        f"+ {len(regen_tickers)} regen-missing "
        f"(skipping {len(candidates) - len(pending)} already done)"
    )

    if refresh_on_signals:
        pending.sort(key=lambda symbol: priority.get(symbol, (False, False, "", symbol)))
    if limit:
        pending = pending[:limit]

    # The live site uses reviewed Sol output. Never let scheduled provider calls
    # replace it. Rebuild a local review queue atomically on each timer tick.
    if refresh_on_signals and not dry_run:
        queue = ROOT / "data" / "cache" / "ai-news-review.json"
        queue.parent.mkdir(parents=True, exist_ok=True)
        entries = {}
        for symbol in pending:
            period = detect_latest_ticker_period(fin, symbol)
            entries[symbol] = {
                "name": names.get(symbol, (symbol,))[0],
                "financials": financial_snapshot(fin, symbol, *period) if period else {},
                "news": news_for(symbol),
            }
        with tempfile.NamedTemporaryFile(mode="w", dir=queue.parent, delete=False, encoding="utf-8") as tmp:
            json.dump({"checked_at": datetime.now(timezone.utc).isoformat(), "stocks": entries},
                      tmp, ensure_ascii=False)
        os.replace(tmp.name, queue)
        print(f"Queued {len(entries)} stocks for review. No provider calls or publication.")
        for conn in (fin, scr, cmp, cache, stats_conn, news_conn, disclosures_conn):
            if conn is not None:
                conn.close()
        return

    failed = 0
    done_ai = 0
    done_rule = 0

    for ticker in pending:
        recent_news = news_for(ticker)
        analysis_year, analysis_q = year, q
        if tickers_override or force_news_refresh or refresh_on_signals or retry_ai_fallbacks:
            ticker_period = detect_latest_ticker_period(fin, ticker) or company_news_quarter(recent_news)
            if ticker_period:
                analysis_year, analysis_q = ticker_period
        ticker_quarter_label = f"Q{analysis_q}.{analysis_year}"
        name = names.get(ticker, (ticker,))[0] or ticker

        sector_row = scr.execute(
            "SELECT viSector FROM screening_data WHERE ticker=?", (ticker,)
        ).fetchone()
        sector = sector_row[0] if sector_row and sector_row[0] else "Chưa phân loại"

        has_news = len(recent_news) > 0

        if dry_run:
            print(f"  [{ticker}] DRY RUN — {ticker_quarter_label}, news={len(recent_news)}")
            continue

        if has_news:
            financials = financial_snapshot(fin, ticker, analysis_year, analysis_q)
            combined_prompt = build_news_prompt(ticker, name, sector, recent_news, financials)
            ai_ok = False
            for attempt in range(2):
                try:
                    combined_raw, model_used = generate(combined_prompt, groq_models=NEWS_GROQ_MODELS)
                    valuation, news_thesis = save_analysis(
                        cache, ticker, analysis_year, analysis_q, combined_raw, model_used, recent_news, financials
                    )
                    print(f"  [{ticker}] {name} [AI/{model_used}]: saved")
                    done_ai += 1
                    if notify_telegram_results:
                        notify_telegram(
                            build_telegram_message(
                                ticker, name, ticker_quarter_label, news_thesis,
                            )
                        )
                    delay = GROQ_RATE_LIMIT_DELAY if model_used.startswith("groq:") else RATE_LIMIT_DELAY
                    time.sleep(delay)
                    ai_ok = True
                    break
                except Exception as e:
                    if isinstance(e, ProvidersUnavailableError):
                        print(f"  [{ticker}] Providers unavailable, retaining published results", flush=True)
                        raise
                    if attempt == 0:
                        print(f"  [{ticker}] AI error (attempt 1): {e} — retrying in 30s")
                        time.sleep(30)
                    else:
                        print(f"  [{ticker}] AI exhausted after 2 attempts: {e} — falling back to rule-based")

            if ai_ok:
                continue
            failed += 1
            if cache.execute("SELECT 1 FROM ai_financial_analysis WHERE ticker=?", (ticker,)).fetchone():
                continue

        if not has_news and cache.execute(
            "SELECT 1 FROM ai_financial_analysis WHERE ticker=?", (ticker,)
        ).fetchone():
            continue
        if not fetch_stock_data(fin, ticker, analysis_year, analysis_q):
            print(f"  [{ticker}] No financial report for a rule-based analysis, skip")
            continue
        model = "rule-based-fallback" if has_news else "rule-based"
        try:
            analysis_json, news_json = build_rule_based_analysis(
                ticker=ticker, name=name, sector=sector,
                market_ctx=fetch_market_context(scr, cmp, ticker),
                pe_pb_avgs=fetch_pe_pb_averages(stats_conn, ticker),
                sector_avgs=fetch_sector_averages(scr, stats_conn, ticker),
                tech=fetch_technical_summary(ticker), valuation_models=None,
                forecast_years=fetch_forecast_years(cache, ticker),
            )
            # Preserve a published AI article, including one written concurrently.
            with cache:
                saved = cache.execute(
                    """INSERT INTO ai_financial_analysis
                        (ticker, year_report, quarter_report, analysis_vi,
                         analysis_json, news_json, model, generated_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                       ON CONFLICT(ticker, year_report, quarter_report) DO UPDATE SET
                         analysis_vi=excluded.analysis_vi, analysis_json=excluded.analysis_json,
                         news_json=excluded.news_json, model=excluded.model, generated_at=excluded.generated_at
                       WHERE ai_financial_analysis.model LIKE 'rule-based%'""",
                    (ticker, analysis_year, analysis_q, name, analysis_json, news_json,
                     model, datetime.now(timezone.utc).isoformat()),
                ).rowcount
            if saved:
                print(f"  [{ticker}] {name} [{model}]: saved")
                done_rule += 1
        except Exception as exc:
            print(f"  [{ticker}] {model} failed: {exc}")

    print(f"\nDone: {done_ai} AI + {done_rule} rule-based analyses for {quarter_label}")
    fin.close(); scr.close(); cmp.close(); cache.close()
    stats_conn.close()
    if news_conn:
        news_conn.close()
    if disclosures_conn:
        disclosures_conn.close()
    if failed:
        raise RuntimeError(f"{failed} stock analyses failed validation or generation")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--ticker", nargs="+", help="Specific tickers to analyze")
    parser.add_argument("--limit", type=int, default=0, help="Max tickers to process")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--regen-missing", action="store_true",
                        help="Re-generate tickers that have analysis_vi but missing news_json (old format)")
    parser.add_argument("--force-news-refresh", action="store_true",
                        help="Backfill an insight record for every listed ticker; use AI when company news exists")
    parser.add_argument("--refresh-on-signals", action="store_true",
                        help="Queue material news, new reports and price moves locally for Sol review without publishing")
    parser.add_argument("--retry-ai-fallbacks", action="store_true",
                        help="Retry tickers whose prior AI call fell back to deterministic analysis")
    notification_group = parser.add_mutually_exclusive_group()
    notification_group.add_argument(
        "--notify-telegram",
        dest="notify_telegram",
        action="store_true",
        help="Send one Telegram result for every successful AI analysis",
    )
    notification_group.add_argument(
        "--no-notify-telegram",
        dest="notify_telegram",
        action="store_false",
        help="Do not send Telegram AI-result notifications",
    )
    parser.set_defaults(notify_telegram=None)
    args = parser.parse_args()
    run(
        args.ticker,
        args.limit,
        args.dry_run,
        regen_missing=args.regen_missing,
        force_news_refresh=args.force_news_refresh,
        refresh_on_signals=args.refresh_on_signals,
        retry_ai_fallbacks=args.retry_ai_fallbacks,
        notify_telegram_results=args.notify_telegram,
    )
