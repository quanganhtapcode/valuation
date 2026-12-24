#!/usr/bin/env python3
"""Store official economic release dates (Vietnam and US) in econ_calendar.sqlite.

Sources are the publishers' own calendars: NSO Vietnam, BEA, BLS and the Federal
Reserve. Dates only; econ_figures.py adds forecasts and results. A failing source
keeps the rows from its last successful run.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sqlite3
import sys
from pathlib import Path
from typing import NamedTuple
from zoneinfo import ZoneInfo

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from backend.db import db_file

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
US_TZ = ZoneInfo("America/New_York")
HISTORY_DAYS = 366

NSO_URL = "https://www.nso.gov.vn/lich-pho-bien-thong-tin/"
BEA_URL = "https://www.bea.gov/news/schedule/ics/online-calendar-subscription.ics"
BLS_URL = "https://www.bls.gov/schedule/news_release/bls.ics"
FED_URL = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"

MONTHS = {name: i for i, name in enumerate(
    ("January", "February", "March", "April", "May", "June", "July", "August",
     "September", "October", "November", "December"), 1)}
ROMAN = {"I": 1, "II": 2, "III": 3, "IV": 4}

# Release day per month of 2027, 8:30 a.m. ET, each covering the previous month.
# OMB, Schedule of Release Dates for Principal Federal Economic Indicators for 2027.
# BLS dates apply only until the BLS calendar itself lists that month.
US_2027 = {
    "us_jobs": (8, 5, 5, 2, 7, 4, 2, 6, 3, 8, 5, 3),
    "us_cpi": (13, 11, 10, 13, 12, 10, 14, 11, 14, 14, 10, 10),
    "us_ppi": (14, 12, 12, 14, 13, 11, 15, 10, 10, 15, 12, 15),
    "us_retail": (15, 17, 16, 16, 14, 16, 16, 16, 16, 15, 16, 15),
}
HIGH = {"vn_cpi", "vn_gdp", "us_fomc", "us_cpi", "us_jobs", "us_pce", "us_gdp_advance"}


class Release(NamedTuple):
    kind: str
    date: str  # Vietnam calendar date
    starts_at: str | None  # UTC, None when the publisher gives only a date
    period: str | None  # YYYY-MM or YYYY-Qn


def _timed(kind: str, when: dt.datetime, period: str | None) -> Release:
    return Release(kind, when.astimezone(VN_TZ).date().isoformat(),
                   when.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), period)


def _previous_month(day: dt.date) -> str:
    return (day.replace(day=1) - dt.timedelta(days=1)).strftime("%Y-%m")


def _us_period(text: str) -> str | None:
    if match := re.search(r"([1-4])(?:st|nd|rd|th) Quarter\D*(\d{4})", text):
        return f"{match[2]}-Q{match[1]}"
    if match := re.search(rf"({'|'.join(MONTHS)})\b\D*(\d{{4}})", text):
        return f"{match[2]}-{MONTHS[match[1]]:02d}"
    return None


def _ics_events(text: str) -> list[tuple[str, dt.datetime]]:
    events = []
    for block in re.sub(r"\r?\n[ \t]", "", text).split("BEGIN:VEVENT")[1:]:
        start = re.search(r"^DTSTART[^:\r\n]*:(\d{8}T\d{6})(Z?)", block, re.M)
        title = re.search(r"^SUMMARY:(.+?)\r?$", block, re.M)
        if start and title:
            zone = dt.timezone.utc if start[2] else US_TZ
            events.append((title[1].replace("\\,", ",").strip(),
                           dt.datetime.strptime(start[1], "%Y%m%dT%H%M%S").replace(tzinfo=zone)))
    return events


def parse_bea(text: str) -> list[Release]:
    kinds = (("GDP (Advance", "us_gdp_advance"), ("GDP (Second", "us_gdp_second"),
             ("GDP (Third", "us_gdp_third"), ("Personal Income and Outlays", "us_pce"),
             ("U.S. International Trade in Goods and Services", "us_trade"))
    return [_timed(kind, when, _us_period(title)) for title, when in _ics_events(text)
            for prefix, kind in kinds if title.startswith(prefix)]


def parse_bls(text: str) -> list[Release]:
    kinds = {"Employment Situation": "us_jobs", "Consumer Price Index": "us_cpi", "Producer Price Index": "us_ppi"}
    listed = [(kinds[title], when) for title, when in _ics_events(text) if title in kinds]
    if not listed:
        raise ValueError("BLS calendar has no headline releases")
    covered = {(kind, when.year, when.month) for kind, when in listed}
    for kind, days in US_2027.items():
        listed += [(kind, dt.datetime(2027, month, day, 8, 30, tzinfo=US_TZ))
                   for month, day in enumerate(days, 1) if (kind, 2027, month) not in covered]
    return [_timed(kind, when, _previous_month(when.date())) for kind, when in listed]


def parse_fed(text: str) -> list[Release]:
    releases = []
    for section in re.split(r"(?=\d{4} FOMC Meetings)", text)[1:]:
        year = int(section[:4])
        for month, days in re.findall(
                r'fomc-meeting__month[^>]*>\s*<strong>([A-Za-z/]+)</strong>.*?fomc-meeting__date[^>]*>\s*(\d+-\d+)\*?\s*<',
                section, re.S):
            # A meeting across two months reads "Apr/May" with days "30-1".
            name = month.split("/")[-1][:3]
            number = next(i for full, i in MONTHS.items() if full.startswith(name))
            # The statement is released at 2 p.m. ET on the last day.
            releases.append(_timed("us_fomc", dt.datetime(year, number, int(days.split("-")[1]), 14, tzinfo=US_TZ), None))
    return releases


def _vn_period(text: str) -> str | None:
    years = re.findall(r"20\d{2}", text)
    if not years:
        return None
    if match := re.search(r"th[aá]ng (\d{1,2})\b", text):
        return f"{years[-1]}-{int(match[1]):02d}"
    if match := re.search(r"qu\S+ (IV|III|II|I)\b", text):
        return f"{years[-1]}-Q{ROMAN[match[1]]}"
    return None


def parse_nso(text: str) -> list[Release]:
    kinds = (("Tổng sản phẩm trong nước (GDP) q", "vn_gdp"), ("Chỉ số giá tiêu dùng (CPI)", "vn_cpi"),
             ("Chỉ số sản xuất công nghiệp", "vn_iip"), ("Doanh thu bán lẻ hàng hóa", "vn_retail"),
             ("Trị giá hàng hóa xuất khẩu, nhập khẩu", "vn_trade"))
    marker = "var events="
    items, _ = json.JSONDecoder().raw_decode(text[text.index(marker) + len(marker):])
    releases = []
    for item in items:
        title = str(item.get("title") or "")
        # The page writes single-digit months as "2027-3--03".
        day = re.fullmatch(r"(\d{4})-(\d{1,2})-+(\d{1,2})", str(item.get("date") or "").strip())
        kind = next((kind for prefix, kind in kinds if title.startswith(prefix)), None)
        if kind and day:
            try:
                date = dt.date(*map(int, day.groups())).isoformat()
            except ValueError:
                continue
            releases.append(Release(kind, date, None, _vn_period(title)))
    return releases


SOURCES = {"nso": (NSO_URL, parse_nso), "bea": (BEA_URL, parse_bea),
           "bls": (BLS_URL, parse_bls), "fed": (FED_URL, parse_fed)}


def store(conn: sqlite3.Connection, source: str, releases: list[Release], today: dt.date) -> int:
    """Replace the source's upcoming rows; past rows stay as history."""
    since = (today - dt.timedelta(days=HISTORY_DAYS)).isoformat()
    rows = {(r.kind, r.date): r for r in releases if r.date >= since}
    if not any(date >= today.isoformat() for _, date in rows):
        raise ValueError("no upcoming releases")
    with conn:
        conn.execute("DELETE FROM releases WHERE source = ? AND date >= ?", (source, today.isoformat()))
        conn.executemany(
            "INSERT OR REPLACE INTO releases (kind, date, starts_at, period, importance, source) VALUES (?,?,?,?,?,?)",
            [(*r, "high" if r.kind in HIGH else "medium", source) for r in rows.values()])
        conn.execute("INSERT OR REPLACE INTO source_status VALUES (?, ?)",
                     (source, dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")))
    return len(rows)


def ensure_schema(conn: sqlite3.Connection) -> None:
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS releases (
            kind TEXT NOT NULL, date TEXT NOT NULL, starts_at TEXT, period TEXT,
            importance TEXT NOT NULL, source TEXT NOT NULL, PRIMARY KEY (kind, date));
        CREATE INDEX IF NOT EXISTS idx_releases_date ON releases(date);
        CREATE TABLE IF NOT EXISTS figures (
            kind TEXT NOT NULL, date TEXT NOT NULL, position INTEGER NOT NULL, name TEXT NOT NULL,
            actual REAL, forecast REAL, previous REAL, unit TEXT NOT NULL, PRIMARY KEY (kind, date, name));
        CREATE TABLE IF NOT EXISTS source_status (source TEXT PRIMARY KEY, updated_at TEXT NOT NULL);
    """)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default=db_file("econ_calendar"))
    args = parser.parse_args()
    today = dt.datetime.now(VN_TZ).date()
    conn = sqlite3.connect(args.db)
    failed = 0
    try:
        ensure_schema(conn)
        for source, (url, parse) in SOURCES.items():
            try:
                response = requests.get(url, timeout=30, headers={"User-Agent": "economic-calendar/1.0"})
                response.raise_for_status()
                response.encoding = "utf-8"
                print(f"{source}: {store(conn, source, parse(response.text), today)} releases")
            except Exception as exc:
                failed += 1
                print(f"{source}: kept previous dates, refresh failed: {exc}", file=sys.stderr)
    finally:
        conn.close()
    return 1 if failed == len(SOURCES) else 0


if __name__ == "__main__":
    raise SystemExit(main())
