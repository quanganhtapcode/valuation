#!/usr/bin/env python3
"""Send the past week's downloads to Telegram: how many, by which IP address, what and when.

    python automation/export_report.py --dry-run             # print instead of sending
    python automation/export_report.py --days 30 --dry-run
"""

from __future__ import annotations

import argparse
import html
import socket
import sqlite3
import subprocess
import sys
from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from automation.earnings_alert import TELEGRAM_SAFE_LENGTH, send_telegram, telegram_config
from backend.services.export_log import LOG_FILE

KINDS = {"vietcap": "Excel gốc Vietcap", "financials": "Báo cáo tài chính", "market": "Dữ liệu thị trường", "events": "Lịch sự kiện"}
DATASETS = {
    "stock-prices": "Giá cổ phiếu", "adjusted-prices": "Giá cổ phiếu điều chỉnh", "daily-ratios": "P/E, P/B hằng ngày",
    "index-prices": "Giá chỉ số", "index-valuations": "Định giá VNINDEX", "market-breadth": "Độ rộng thị trường",
    "companies": "Danh sách công ty", "hose-boards": "Bảng HOSE", "screener": "Bộ lọc cổ phiếu", "foreign-flow": "Khối ngoại",
    "macro-prices": "Vĩ mô và giá quốc tế", "fund-nav": "NAV quỹ", "news-events": "Tin tức, sự kiện",
}
EXCHANGES = {"HOSE", "HNX", "UPCOM"}
TOP_ITEMS, TOP_IPS, FILES_PER_IP = 5, 15, 4


def own_addresses() -> set[str]:
    """This server's addresses, whose downloads are only checks."""
    try:
        output = subprocess.run(["hostname", "-I"], capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        output = ""
    return {"127.0.0.1", "::1", socket.gethostname(), *output.split()}


def load(start: datetime, end: datetime) -> list[sqlite3.Row]:
    if not LOG_FILE.exists():
        return []
    with closing(sqlite3.connect(f"{LOG_FILE.as_uri()}?mode=ro", uri=True, timeout=5)) as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute("SELECT * FROM exports WHERE at >= ? AND at < ? ORDER BY at",
                                  (f"{start:%Y-%m-%d %H:%M:%S}", f"{end:%Y-%m-%d %H:%M:%S}")).fetchall()
    own = own_addresses()
    return [row for row in rows if row["ip"] not in own]


def subject(row) -> str:
    """What was downloaded, such as "Báo cáo tài chính: 100 mã (AAA, ABT, ACB...)"."""
    items, name = (row["items"] or "").strip(), KINDS.get(row["kind"], row["kind"])
    if row["kind"] == "market" and items:
        dataset, _, items = items.partition(" ")
        name = DATASETS.get(dataset, dataset)
    names = [item.strip() for item in items.split(",") if item.strip()]
    if "scope=market" in (row["query"] or "") and (not names or {"HOSE", "UPCOM"} <= set(names)):
        scope = "toàn thị trường"
    elif names and set(names) <= EXCHANGES:
        scope = f"sàn {', '.join(names)}"
    elif len(names) > 4:
        # The log keeps the first 500 characters, so a longer list has no exact count.
        count = f"hơn {len(names) - 1}" if len(row["items"]) >= 500 else len(names)
        scope = f"{count} mã ({', '.join(names[:3])}...)"
    else:
        scope = ", ".join(names)
    text = f"{name}: {scope}" if scope else name
    return text if len(text) <= 80 else f"{text[:77]}..."


def period(years: str | None) -> str:
    """ "2015-01-01 to 2026-12-27" as "01/2015-12/2026"; plain years stay as they are."""
    parts = (years or "").split(" to ")
    if len(parts) == 2 and all(len(part) == 10 for part in parts):
        return "-".join(f"{part[5:7]}/{part[:4]}" for part in parts)
    return (years or "")[:30]


def describe(row) -> str:
    return " · ".join(filter(None, (subject(row), (row["format"] or "").upper()[:10], period(row["years"]))))


def clock(at: str) -> str:
    return f"{datetime.fromisoformat(at):%H:%M %d/%m}"


def file_lines(downloads: list) -> list[str]:
    """One line per file with its download time, latest first."""
    times = defaultdict(list)
    for row in downloads:
        times[describe(row)].append(row["at"])
    lines = []
    for text, at in sorted(times.items(), key=lambda item: max(item[1]), reverse=True):
        first, last = clock(min(at)), clock(max(at))
        since = f", lần đầu {first}" if first != last else ""
        repeat = f" (×{len(at)}{since})" if len(at) > 1 else ""
        lines.append(f"   • {last}: {html.escape(text)}{repeat}")
    return lines


def render(start: datetime, end: datetime, rows: list, before: list) -> str:
    days = (end - start).days
    title = f"<b>📥 Lượt tải {days} ngày qua</b> ({start:%d/%m} đến {end:%d/%m/%Y})"
    earlier = f"{days} ngày trước đó: {len(before)} lượt"
    if not rows:
        return f"{title}\nKhông có lượt tải nào.\n{earlier}"
    people = defaultdict(list)
    for row in rows:
        people[row["ip"]].append(row)
    lines = [title, f"<b>{len(rows)}</b> lượt từ <b>{len(people)}</b> IP", earlier, "", "<b>Tải nhiều nhất</b>"]
    lines += [f"{count} × {html.escape(name)}" for name, count in Counter(map(subject, rows)).most_common(TOP_ITEMS)]
    lines += ["", "<b>Theo IP</b>"]
    ranked = sorted(people.items(), key=lambda item: -len(item[1]))
    shown = 0
    for ip, downloads in ranked[:TOP_IPS]:
        country = next((row["country"] for row in downloads if row["country"]), "")
        files = file_lines(downloads)
        block = [f"<code>{html.escape(ip)}</code>{f' ({html.escape(country)})' if country else ''}: {len(downloads)} lượt"]
        block += files[:FILES_PER_IP]
        if len(files) > FILES_PER_IP:
            block.append(f"   • và {len(files) - FILES_PER_IP} loại khác")
        if len("\n".join(lines + block)) > TELEGRAM_SAFE_LENGTH - 60:
            break
        lines += block
        shown += 1
    if shown < len(ranked):
        lines.append(f"... và {len(ranked) - shown} IP khác")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--days", type=int, default=7)
    parser.add_argument("--dry-run", action="store_true")
    options = parser.parse_args()
    if options.days < 1:
        parser.error("--days must be at least 1")
    end, span = datetime.now(), timedelta(days=options.days)
    text = render(end - span, end, load(end - span, end), load(end - 2 * span, end - span))
    if options.dry_run:
        print(text)
        return 0
    token, chat_id = telegram_config()
    if not token or not chat_id:
        print("Missing TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID", file=sys.stderr)
        return 1
    try:
        send_telegram(token, chat_id, text)
    except RuntimeError as error:
        print(str(error).replace(token, "***"), file=sys.stderr)
        return 1
    print(f"{datetime.now():%Y-%m-%d %H:%M} sent the report for {options.days} days")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
