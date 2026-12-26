"""Evidence and validation shared by scheduled and reviewed stock news updates."""
from __future__ import annotations

import json
import math
import re
import sqlite3
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlsplit

MATERIAL = re.compile(
    r"lợi nhuận|lãi (?:ròng|sau thuế)|báo lỗ|báo cáo tài chính|bctc|cổ tức|"
    r"phát hành|trái phiếu|trúng thầu|xử phạt|đình chỉ|kiểm toán|thoái vốn|"
    r"khởi công|sáp nhập|mua lại|tăng vốn|chào bán|vỡ nợ|hủy niêm yết", re.I
)


def financial_snapshot(fin: sqlite3.Connection, ticker: str, year: int, q: int) -> dict:
    """Quarterly VND billions. Omit old reports and unsupported revenue fields."""
    today = date.today()
    age = (today.year - year) * 4 + (today.month - 1) // 3 + 1 - q
    if not 0 <= age <= 4:
        return {}
    rows = dict((y, (rev, profit)) for y, rev, profit in fin.execute(
        """SELECT year_report, isa3, isa20 FROM income_statement
           WHERE ticker=? AND period_kind='QUARTER' AND year_report IN (?,?)
             AND quarter_report=?""", (ticker, year, year - 1, q)
    ))
    if year not in rows:
        return {}
    result = {}
    for key, value, prior in zip(("revenue", "profit"), rows[year], rows.get(year - 1, (None, None))):
        if value is None or not math.isfinite(value) or (key == "revenue" and value <= 0):
            continue
        result[key] = round(value / 1e9, 2)
        if prior and math.isfinite(prior) and prior > 0 and 0 <= value < 11 * prior:
            result[key + "_yoy"] = round((value / prior - 1) * 100, 1)
    if not result:
        return {}
    cash = fin.execute(
        """SELECT cfa18 FROM cash_flow WHERE ticker=? AND period_kind='QUARTER'
           AND year_report=? AND quarter_report=?""", (ticker, year, q)
    ).fetchone()
    if cash and cash[0] is not None and math.isfinite(cash[0]) and "revenue" in result:
        result["operating_cash"] = round(cash[0] / 1e9, 2)
    return dict(period=f"Q{q}.{year}", **result)


def source_record(item: dict) -> dict:
    record = {k: item[k] for k in ("id", "date", "title", "source")}
    url = str(item.get("url") or "").strip()
    try:
        parsed = urlsplit(url)
        if parsed.scheme == "https" and parsed.hostname and not parsed.username:
            record["url"] = url
    except ValueError:
        pass
    return record


def parse_thesis(raw: str, items: list[dict], financials: dict) -> dict:
    """Only persist an allowlist of fields. Source metadata never comes from the model."""
    text = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", raw, flags=re.I)
    payload = json.loads(text)
    if not isinstance(payload, dict):
        raise ValueError("Expected a JSON object")
    available = {item["id"]: item for item in items}
    used = set()

    def sentence(value: object, limit: int) -> str:
        if not isinstance(value, str) or not 8 <= len(value.strip()) <= limit or re.search(
            r"giá mục tiêu|khuyến nghị (?:mua|bán|giữ)|nên (?:mua|bán) cổ phiếu|https?://|<[^>]+>", value, re.I
        ):
            raise ValueError("Invalid commentary or investment instruction")
        return value.strip()

    def refs(values: object) -> list[int]:
        if not isinstance(values, list) or not values or len(values) > len(items):
            raise ValueError("Missing source citations")
        ids = []
        for value in values:
            if not re.fullmatch(r"[0-9]{1,3}", str(value)) or int(value) not in available:
                raise ValueError("Unknown citation")
            if int(value) not in ids:
                ids.append(int(value))
        used.update(ids)
        return ids

    sentiment = payload.get("overall_sentiment")
    if sentiment not in ("bullish", "bearish", "mixed"):
        raise ValueError("Invalid sentiment")
    result = {
        "summary": sentence(payload.get("summary"), 1200),
        "summary_news_ids": refs(payload.get("summary_news_ids")),
        "overall_sentiment": sentiment,
        "watch_out": sentence(payload.get("watch_out"), 600),
    }
    for key in ("bull_case", "bear_case"):
        points = payload.get(key)
        if not isinstance(points, list) or len(points) > 3 or any(not isinstance(p, dict) for p in points):
            raise ValueError("Invalid evidence list")
        result[key] = [{"point": sentence(p.get("point"), 650), "news_ids": refs(p.get("news_ids"))}
                       for p in points]
    if (sentiment == "bullish" and not result["bull_case"]) or (sentiment == "bearish" and not result["bear_case"]):
        raise ValueError("Directional sentiment without supporting case")
    sources = [source_record(available[i]) for i in sorted(used)]
    result.update(sources=sources, financials=financials, version=2,
                  reviewed_at=datetime.now(timezone.utc).isoformat(),
                  key_events=list(dict.fromkeys(
                      f"{s['source']} · {date.fromisoformat(s['date']):%d/%m/%Y}" for s in sources)))
    return result


def refresh_needed(previous: dict, items: list[dict], generated: str, today: date) -> bool:
    """Compare title and date so same-day releases can trigger the next run."""
    known = {tuple(row) for row in previous.get("seen_news", [])}
    known.update((s["date"], s["title"]) for s in previous.get("sources", []))
    cutoff = today - timedelta(days=14)
    fresh = [i for i in items if (i["date"], i["title"]) not in known
             and i["date"] >= cutoff.isoformat() and (known or i["date"] >= generated[:10])]
    return (len(fresh) >= 3 or any(MATERIAL.search(i["title"]) for i in fresh)
            or bool(fresh and (today - date.fromisoformat(generated[:10])).days >= 7))


def earnings_context(metrics: dict) -> str:
    """A factual comparison for filings without an operating narrative."""
    if "profit" not in metrics:
        return ""
    profit = metrics["profit"]
    if abs(profit) < 0.01:
        return ""
    amount = f"{abs(profit):,.2f}".translate(str.maketrans(".,", ",."))
    outcome = "lãi sau thuế" if profit > 0 else "lỗ sau thuế"
    yoy = metrics.get("profit_yoy")
    comparison = ""
    if yoy and profit > 0 and abs(yoy) < 1000:
        direction = "tăng" if yoy > 0 else "giảm"
        rate = f"{abs(yoy):.1f}".replace(".", ",")
        comparison = f", {direction} {rate}% so với cùng kỳ"
    return f"Theo BCTC {metrics['period']}, doanh nghiệp {outcome} {amount} tỷ đồng{comparison}."
