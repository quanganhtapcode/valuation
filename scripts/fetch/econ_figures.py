#!/usr/bin/env python3
"""Store results, forecasts and previous values for the releases in econ_calendar.sqlite.

US figures come from TradingView's economic calendar. Vietnamese figures are read
from the monthly report NSO publishes at 9 a.m. on release day; nobody publishes a
consensus forecast for them. Run econ_calendar.py first: it owns the release dates.
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import re
import sqlite3
import sys
import unicodedata
from pathlib import Path
from typing import NamedTuple

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from backend.db import db_file
from scripts.fetch.econ_calendar import VN_TZ, _timed, ensure_schema

US_URL = "https://economic-calendar.tradingview.com/events"
NSO_URL = "https://www.nso.gov.vn/wp-json/wp/v2/posts"
CHUNK_DAYS = 45  # TradingView returns at most 2,000 events per request.
PENDING_DAYS = 4

# Release kind -> TradingView title -> our name, in display order.
US_FIGURES = {
    "us_fomc": {"Interest Rate": "rate"},
    "us_cpi": {"Inflation Rate YoY": "yoy", "Inflation Rate MoM": "mom",
               "Core Inflation Rate YoY": "core_yoy", "Core Inflation Rate MoM": "core_mom"},
    "us_ppi": {"PPI YoY": "yoy", "PPI MoM": "mom", "Core PPI YoY": "core_yoy", "Core PPI MoM": "core_mom"},
    "us_pce": {"PCE Price Index YoY": "yoy", "PCE Price Index MoM": "mom",
               "Core PCE Price Index YoY": "core_yoy", "Core PCE Price Index MoM": "core_mom",
               "Personal Income MoM": "income_mom", "Personal Spending MoM": "spending_mom"},
    "us_jobs": {"Non Farm Payrolls": "payrolls", "Unemployment Rate": "unemployment",
                "Average Hourly Earnings YoY": "wages_yoy"},
    "us_retail": {"Retail Sales MoM": "mom", "Retail Sales Ex Autos MoM": "ex_autos_mom"},
    "us_trade": {"Balance of Trade": "balance"},
    "us_gdp_advance": {"GDP Growth Rate QoQ Adv": "growth_annualized"},
    "us_gdp_second": {"GDP Growth Rate QoQ 2nd Est": "growth_annualized"},
    "us_gdp_third": {"GDP Growth Rate QoQ Final": "growth_annualized"},
}
VN_MONTHS = ("Một", "Hai", "Ba", "Tư", "Năm", "Sáu", "Bảy", "Tám", "Chín", "Mười", "Mười Một", "Mười Hai")


class Figure(NamedTuple):
    name: str
    actual: float | None
    forecast: float | None
    previous: float | None
    unit: str  # "%", "K" (thousand) or "$B"


def parse_us(events: list[dict]) -> dict[tuple[str, str], list[Figure]]:
    """Figures keyed by (kind, Vietnam date), the key of the releases table."""
    titles = {title: (kind, name) for kind, names in US_FIGURES.items() for title, name in names.items()}
    found: dict[tuple[str, str], dict[str, Figure]] = {}
    # A delayed release can carry two months at once; the latest one wins.
    for event in sorted(events, key=lambda e: e.get("referenceDate") or ""):
        if event.get("country") != "US" or event.get("title") not in titles:
            continue
        kind, name = titles[event["title"]]
        unit = {"us_trade": "$B"}.get(kind, "K" if name == "payrolls" else "%")
        when = dt.datetime.fromisoformat(event["date"].replace("Z", "+00:00")).astimezone(VN_TZ)
        found.setdefault((kind, when.date().isoformat()), {})[name] = Figure(
            name, event.get("actual"), event.get("forecast"), event.get("previous"), unit)
    return {key: [names[name] for name in US_FIGURES[key[0]].values() if name in names] for key, names in found.items()}


def _signed(word: str, number: str) -> float:
    value = float(number.replace(".", "").replace(",", "."))
    return -value if word in ("giảm", "nhập siêu") else value


def parse_nso(report: str, month: int) -> dict[str, dict[str, float]]:
    """Read the headline figures of `month` from the report's HTML."""
    text = unicodedata.normalize("NFC", html.unescape(re.sub(r"<[^>]+>", " ", report)))
    text = re.sub(r"\s+", " ", re.sub(r"\[\s*\d+\s*\]", " ", text))
    this_month = rf"tháng (?:{VN_MONTHS[month - 1]}|0?{month})(?! Một| Hai|\d)(?:/\d{{4}}| năm \d{{4}})?"
    change = r"(tăng|giảm)(?: nhẹ)?(?: ước)?(?: đạt)? ([\d.,]*\d) ?%"
    year_on_year = rf"{change} so với cùng kỳ năm (?:trước|\d{{4}})"
    # Text up to the year-to-date sentence, which repeats the same wording.
    same_month = r"(?:(?!Tính chung|Bình quân|[Qq]uý ).){0,260}?"
    patterns = {
        ("vn_cpi", "yoy"): rf"\(CPI ?\) {this_month} {same_month}{year_on_year}",
        ("vn_cpi", "mom"): rf"\(CPI ?\) {this_month} {change} so với tháng trước",
        ("vn_iip", "yoy"): rf"công nghiệp (?:\(IIP\) )?{this_month} {same_month}{year_on_year}",
        # Quarter-end reports give only the quarter's industrial output.
        ("vn_iip", "quarter_yoy"): rf"\(IIP\) quý [IV ]+/[\d ]{{4,8}}(?:ước )?(?:tính )?{year_on_year}",
        ("vn_retail", "yoy"): rf"dịch vụ tiêu dùng (?:theo giá hiện hành )?{this_month} {same_month}{year_on_year}",
        ("vn_trade", "balance"): rf"[Cc]án cân thương mại hàng hóa {this_month} (?:(?!Tính chung)[^.]){{0,120}}?(xuất siêu|nhập siêu) ([\d.,]*\d) tỷ USD",
        ("vn_trade", "exports_yoy"): rf"[Xx]uất khẩu hàng hóa {this_month} {same_month}{year_on_year}",
        ("vn_gdp", "yoy"): rf"\(GDP\) quý [IV ]+/[\d ]{{4,8}}(?:(?!Trong đó).){{0,160}}?{year_on_year}",
    }
    found: dict[str, dict[str, float]] = {}
    for (kind, name), pattern in patterns.items():
        if match := re.search(pattern, text):
            found.setdefault(kind, {})[name] = _signed(match[1], match[2])
    return found


def store(conn: sqlite3.Connection, kind: str, date: str, figures: list[Figure]) -> None:
    """Save figures without letting an empty result erase a published one."""
    with conn:
        conn.executemany("""
            INSERT INTO figures (kind, date, position, name, actual, forecast, previous, unit) VALUES (?,?,?,?,?,?,?,?)
            ON CONFLICT (kind, date, name) DO UPDATE SET position = excluded.position, unit = excluded.unit,
                actual = COALESCE(excluded.actual, actual), forecast = COALESCE(excluded.forecast, forecast),
                previous = COALESCE(excluded.previous, previous)""",
            [(kind, date, position, *figure) for position, figure in enumerate(figures)])


def fetch_us(conn: sqlite3.Connection, start: dt.date, end: dt.date) -> int:
    saved = 0
    today = dt.datetime.now(VN_TZ).date()
    known = set(conn.execute("SELECT kind, date FROM releases"))
    while start < end:
        stop = min(start + dt.timedelta(days=CHUNK_DAYS), end)
        response = requests.get(US_URL, timeout=30, headers={"Origin": "https://www.tradingview.com", "User-Agent": "Mozilla/5.0"},
                                params={"from": f"{start}T00:00:00.000Z", "to": f"{stop}T00:00:00.000Z", "countries": "US"})
        response.raise_for_status()
        events = response.json().get("result") or []
        if not events:
            raise ValueError("TradingView returned no events")
        # The Census calendar is not a source, so past retail sales dates come from here.
        for event in events:
            if event["title"] == "Retail Sales MoM" and event["date"][:10] < today.isoformat():
                release = _timed("us_retail", dt.datetime.fromisoformat(event["date"].replace("Z", "+00:00")),
                                 (event.get("referenceDate") or "")[:7] or None)
                if (release.kind, release.date) not in known:
                    known.add((release.kind, release.date))
                    with conn:
                        conn.execute("INSERT INTO releases (kind, date, starts_at, period, importance, source) "
                                     "VALUES (?,?,?,?,'medium','tradingview')", release)
        for (kind, date), figures in parse_us(events).items():
            if (kind, date) in known:
                store(conn, kind, date, figures)
                saved += 1
        start = stop
    return saved


def _nso_report(day: dt.date) -> str | None:
    def get(**params: object) -> list[dict]:
        response = requests.get(NSO_URL, timeout=40, headers={"User-Agent": "economic-calendar/1.0"}, params=params)
        response.raise_for_status()
        return response.json()

    posts = get(search="Báo cáo tình hình kinh tế", per_page=100, _fields="id,title",
                after=f"{day - dt.timedelta(days=2)}T00:00:00", before=f"{day + dt.timedelta(days=5)}T00:00:00")
    post = next((p["id"] for p in posts if html.unescape(p["title"]["rendered"]).startswith("Báo cáo tình hình kinh tế")), None)
    return get(include=post, _fields="content")[0]["content"]["rendered"] if post else None


def fetch_vn(conn: sqlite3.Connection, start: dt.date, now: dt.datetime) -> int:
    saved = 0
    today = now.astimezone(VN_TZ).date().isoformat()
    dates = [row[0] for row in conn.execute(
        "SELECT DISTINCT date FROM releases WHERE source = 'nso' AND date BETWEEN ? AND ? ORDER BY date", (start.isoformat(), today))]
    for date in dates:
        kinds = dict(conn.execute("SELECT kind, period FROM releases WHERE source = 'nso' AND date = ?", (date,)))
        period = next((p for p in kinds.values() if p), None)
        if not period:
            continue
        part = period.split("-")[1]
        month = int(part[1]) * 3 if part.startswith("Q") else int(part)
        day = dt.date.fromisoformat(date)
        report = _nso_report(day)
        found = parse_nso(report, month) if report else {}
        for kind in kinds:
            figures = []
            for name, actual in found.get(kind, {}).items():
                # Only the release right before this one counts, even when its figure is missing.
                previous = conn.execute(
                    "SELECT actual FROM figures WHERE kind = ? AND name = ? AND date = "
                    "(SELECT date FROM releases WHERE kind = ? AND date < ? ORDER BY date DESC LIMIT 1 OFFSET ?)",
                    (kind, name, kind, date, 2 if name == "quarter_yoy" else 0)).fetchone()
                figures.append(Figure(name, actual, None, previous and previous[0], "$B" if name == "balance" else "%"))
            if figures:
                store(conn, kind, date, figures)
                saved += 1
            else:
                print(f"nso: no figures for {kind} on {date}", file=sys.stderr)
    return saved


def is_pending(conn: sqlite3.Connection, now: dt.datetime) -> bool:
    """Whether a published release still lacks any of its results."""
    since = (now - dt.timedelta(days=PENDING_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    # NSO gives a date only; it publishes at 9 a.m. in Vietnam, 2 a.m. UTC.
    return conn.execute("""
        SELECT 1 FROM (SELECT *, COALESCE(starts_at, date || 'T02:00:00Z') AS due FROM releases) r
        WHERE due BETWEEN ? AND ? AND COALESCE((
            SELECT MIN(f.actual IS NOT NULL) FROM figures f WHERE f.kind = r.kind AND f.date = r.date), 0) = 0""",
        (since, now.strftime("%Y-%m-%dT%H:%M:%SZ"))).fetchone() is not None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default=db_file("econ_calendar"))
    parser.add_argument("--check-pending", action="store_true", help="exit 3 when every published release has a result")
    parser.add_argument("--days", type=int, default=10, help="how far back to refresh")
    args = parser.parse_args()
    now = dt.datetime.now(dt.timezone.utc)
    conn = sqlite3.connect(args.db, timeout=30)
    failed = 0
    try:
        ensure_schema(conn)
        if args.check_pending:
            return 0 if is_pending(conn, now) else 3
        start = now.date() - dt.timedelta(days=args.days)
        jobs = {"us": lambda: fetch_us(conn, start, now.date() + dt.timedelta(days=45)), "vn": lambda: fetch_vn(conn, start, now)}
        for name, job in jobs.items():
            try:
                print(f"{name}: {job()} releases with figures")
            except Exception as exc:
                failed += 1
                print(f"{name}: kept previous figures, refresh failed: {exc}", file=sys.stderr)
    finally:
        conn.close()
    return 1 if failed == len(jobs) else 0


if __name__ == "__main__":
    raise SystemExit(main())
