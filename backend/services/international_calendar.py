"""Normalize scheduled US economic releases to Vietnam calendar dates."""
import calendar
from datetime import datetime, timezone
from html import unescape
import re
from zoneinfo import ZoneInfo

FED_URL = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
BLS_URL = "https://www.bls.gov/schedule/news_release/bls.ics"
BEA_URL = "https://www.bea.gov/news/schedule/ics/online-calendar-subscription.ics"
SOURCE_PAGES = {
    "Fed": FED_URL,
    "BLS": "https://www.bls.gov/schedule/",
    "BEA": "https://www.bea.gov/news/schedule/full",
}
NEW_YORK = ZoneInfo("America/New_York")
VIETNAM = ZoneInfo("Asia/Ho_Chi_Minh")


def event(source: str, uid: str, kind: str, title: str, start: datetime) -> dict:
    return {
        "id": f"{source}:{uid}",
        "kind": kind,
        "title": title,
        "source": source,
        "sourceUrl": SOURCE_PAGES[source],
        "startsAt": start.astimezone(timezone.utc).isoformat(),
        "date": start.astimezone(VIETNAM).date().isoformat(),
    }


def release_kind(source: str, title: str) -> str | None:
    if source == "BLS":
        if title.startswith("Consumer Price Index"):
            return "cpi"
        if title.startswith(("Employment Situation", "The Employment Situation")):
            return "jobs"
    elif title.startswith("Personal Income and Outlays"):
        return "pce"
    elif re.match(r"(?:GDP|Gross Domestic Product)(?=,|\s*\()", title):
        return "gdp"
    return None


def parse_release_calendar(source: str, content: str) -> list[dict]:
    content = re.sub(r"\r?\n[ \t]", "", content).strip("\ufeff\r\n ")
    if not content.startswith("BEGIN:VCALENDAR") or not content.endswith("END:VCALENDAR"):
        raise ValueError(f"Invalid {source} calendar")
    items = {}
    for block in re.findall(r"BEGIN:VEVENT\r?\n(.*?)END:VEVENT", content, re.S):
        fields = {}
        for line in block.splitlines():
            key, _, value = line.partition(":")
            name = key.split(";", 1)[0]
            fields[name] = (key, value.strip())
        title = fields.get("SUMMARY", ("", ""))[1].replace(r"\,", ",").replace(r"\;", ";")
        kind = release_kind(source, title)
        if not kind:
            continue
        uid = fields["UID"][1]
        if fields.get("STATUS", ("", ""))[1] == "CANCELLED":
            items.pop(uid, None)
            continue
        key, value = fields["DTSTART"]
        zone = timezone.utc if value.endswith("Z") else NEW_YORK
        tzid = re.search(r';TZID="?([^";]+)', key)
        if tzid and not value.endswith("Z"):
            zone = ZoneInfo(tzid[1])
        start = datetime.strptime(value.removesuffix("Z"), "%Y%m%dT%H%M%S").replace(tzinfo=zone)
        items[uid] = event(source, uid, kind, title, start)
    if not items:
        raise ValueError(f"No tracked releases found in {source} calendar")
    return list(items.values())


def parse_fed_calendar(content: str) -> list[dict]:
    panels = re.split(r"(\d{4}) FOMC Meetings\s*</a>", content)
    items = []
    months = {name: index for names in (calendar.month_name, calendar.month_abbr)
              for index, name in enumerate(names) if index}
    for year, panel in zip(panels[1::2], panels[2::2]):
        pairs = re.findall(
            r'fomc-meeting__month[^>]*>(.*?)</div>\s*'
            r'<div[^>]*fomc-meeting__date[^>]*>(.*?)</div>', panel, re.S,
        )
        for month_html, date_html in pairs:
            month = unescape(re.sub(r"<[^>]*>", "", month_html)).strip()
            dates = unescape(re.sub(r"<[^>]*>", "", date_html))
            if "notation vote" in dates.lower():
                continue
            days = re.findall(r"\d+", dates)
            end_month = months[month.split("/")[-1].strip()]
            start = datetime(int(year), end_month, int(days[-1]), 14, tzinfo=NEW_YORK)
            items.append(event("Fed", f"{year}-{end_month:02}", "fomc", "FOMC rate decision", start))
    if not items:
        raise ValueError("No meetings found in the Fed calendar")
    return items
