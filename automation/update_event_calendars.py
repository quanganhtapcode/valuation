"""Refresh calendar snapshots independently so one failed source keeps its last good data."""
import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from functools import partial

import requests

from backend.routes.market.events import _fetch_events
from backend.services.event_snapshots import save_snapshot
from backend.services.international_calendar import (
    BEA_URL, BLS_URL, FED_URL, VIETNAM, parse_fed_calendar, parse_release_calendar,
)

logger = logging.getLogger(__name__)


def fetch_calendar(url, parser):
    response = requests.get(url, timeout=(5, 20))
    response.raise_for_status()
    return parser(response.content.decode("utf-8-sig"))


def refresh(key, fetch):
    started_at = datetime.now(timezone.utc)
    try:
        events = fetch()
        save_snapshot(key, events, started_at)
        logger.info("%s: saved %d events", key, len(events))
        return True
    except Exception:
        logger.exception("%s: refresh failed", key)
        return False


def main() -> int:
    logging.basicConfig(level=logging.INFO)
    today = datetime.now(VIETNAM).date()
    monday = today - timedelta(days=today.weekday())
    jobs = {
        "Fed": partial(fetch_calendar, FED_URL, parse_fed_calendar),
        "BLS": partial(fetch_calendar, BLS_URL, partial(parse_release_calendar, "BLS")),
        "BEA": partial(fetch_calendar, BEA_URL, partial(parse_release_calendar, "BEA")),
    }
    for offset in (0, -1, 1, 2):
        start = monday + timedelta(weeks=offset)
        end = start + timedelta(days=6)
        first, last = start.strftime("%Y%m%d"), end.strftime("%Y%m%d")
        jobs[f"vci:{first}:{last}"] = partial(_fetch_events, first, last, timeout_seconds=25)
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(refresh, jobs.keys(), jobs.values()))
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
