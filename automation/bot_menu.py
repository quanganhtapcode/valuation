"""Button menu of the Telegram bot: who downloaded what, read from the export log.

``automation/excel_updater.py --listen`` owns the bot's only update loop and passes button presses here.
Button data is ``view:days:page:ip``, at most 64 bytes.
"""

from __future__ import annotations

import html
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta

import requests

from automation.earnings_alert import TELEGRAM_SAFE_LENGTH
from automation.export_report import describe, load, subject

COMMANDS = {
    "menu": "Mở menu",
    "downloads": "Xem ai đã tải gì",
    "status": "Trạng thái cập nhật Excel",
    "update": "Cập nhật Excel Vietcap",
}
PERIODS = {1: "24 giờ", 7: "7 ngày", 30: "30 ngày"}
VIEWS = {"sum": "📊 Tổng hợp", "new": "🕒 Mới nhất", "who": "👥 Theo IP"}
PAGE_SIZE = {"new": 8, "who": 8, "ip": 10}
TOP = 5
FIND = "🔎 Gửi địa chỉ IP cần xem, hoặc vài số đầu của nó:"
HOME = "🤖 <b>Menu</b>\nBạn muốn xem gì?"

Keyboard = list[list[dict[str, str]]]


def button(text: str, data: str) -> dict[str, str]:
    return {"text": text, "callback_data": data}


def home() -> tuple[str, Keyboard]:
    return HOME, [
        [button("📥 Lượt tải", "sum:7"), button("🕒 Mới nhất", "new:7")],
        [button("👥 Ai đã tải", "who:7"), button("🔎 Tìm IP", "find")],
        [button("⚙️ Trạng thái", "status"), button("🔑 Cập nhật Excel", "send_token")],
    ]


def back_home() -> Keyboard:
    return [[button("⬅️ Menu", "home")]]


def fit(lines: list[str]) -> str:
    """Join whole lines up to Telegram's limit, so no HTML tag is cut."""
    kept, length = [], 0
    for line in lines:
        length += len(line) + 1
        if length > TELEGRAM_SAFE_LENGTH:
            kept.append("...")
            break
        kept.append(line)
    return "\n".join(kept)


def paged(view: str, items: list, page: int) -> tuple[list, int, int]:
    size = PAGE_SIZE[view]
    pages = max(1, -(-len(items) // size))
    page = min(max(page, 0), pages - 1)
    return items[page * size:(page + 1) * size], page, pages


def pager(view: str, days: int, page: int, pages: int, ip: str = "") -> Keyboard:
    row = []
    if page > 0:
        row.append(button("◀️ Mới hơn" if view != "who" else "◀️ Trước", f"{view}:{days}:{page - 1}:{ip}"))
    if page < pages - 1:
        row.append(button("Cũ hơn ▶️" if view != "who" else "Sau ▶️", f"{view}:{days}:{page + 1}:{ip}"))
    return [row] if row else []


def flag(rows: list) -> str:
    """The country's flag, when Cloudflare knew the country."""
    code = next((row["country"] for row in rows if row["country"]), "")
    if not re.fullmatch("[A-Z]{2}", code) or code == "XX":
        return "🌐"
    return "".join(chr(0x1F1E6 + ord(letter) - ord("A")) for letter in code)


def short(ip: str) -> str:
    """An IPv6 address that fits a phone button: its start names the network, its end the device."""
    return ip if len(ip) <= 20 else f"{ip[:12]}…{ip[-4:]}"


def day(at: str, now: datetime) -> str:
    date = datetime.fromisoformat(at).date()
    name = {0: "Hôm nay, ", 1: "Hôm qua, "}.get((now.date() - date).days, "")
    return f"<b>📅 {name}{date:%d/%m}</b>"


def by_address(rows: list) -> list[tuple[str, list]]:
    people = defaultdict(list)
    for row in rows:
        people[row["ip"]].append(row)
    return sorted(people.items(), key=lambda item: -len(item[1]))


def address_buttons(people: list[tuple[str, list]], days: int) -> Keyboard:
    return [[button(f"{flag(files)} {short(ip)} · {len(files)} lượt", f"ip:{days}:0:{ip}")] for ip, files in people]


def find_address(text: str) -> str | None:
    """The address, or the start of one, when a chat message is nothing else."""
    text = text.strip().lower()
    return text if re.fullmatch(r"\d{1,3}(\.\d{1,3}){1,3}\.?|[0-9a-f]{1,4}(:[0-9a-f]{0,4}){1,7}", text) else None


def downloads(view: str, days: int, page: int = 0, ip: str = "", now: datetime | None = None) -> tuple[str, Keyboard]:
    now = now or datetime.now()
    span = timedelta(days=days)
    rows = load(now - span, now)[::-1]
    people = by_address(rows)
    total = f"<b>{len(rows)}</b> lượt từ <b>{len(people)}</b> IP · {PERIODS[days]} qua"
    empty = [] if rows else ["", "Không có lượt tải nào."]
    keyboard: Keyboard = []
    if view == "sum":
        before = len(load(now - 2 * span, now - span))
        lines = ["<b>📊 Tổng hợp lượt tải</b>", total, *([f"Kỳ trước: {before} lượt"] if before else []), *empty]
        if rows:
            lines += ["", "<b>Tải nhiều nhất</b>"]
            lines += [f"{count}× {html.escape(name)}" for name, count in Counter(map(subject, rows)).most_common(TOP)]
            lines += ["", "<b>IP tải nhiều nhất</b>, bấm để xem chi tiết:"]
        text, keyboard = fit(lines), address_buttons(people[:TOP], days)
    elif view == "new":
        shown, page, pages = paged(view, rows, page)
        lines, last, numbers = ["<b>🕒 Mới nhất</b>", total, *empty], "", []
        for number, row in enumerate(shown, page * PAGE_SIZE[view] + 1):
            if day(row["at"], now) != last:
                last = day(row["at"], now)
                lines += ["", last]
            lines.append(f"<b>{number}.</b> {row['at'][11:16]} · {html.escape(describe(row))}\n"
                         f"      {flag([row])} <code>{html.escape(row['ip'])}</code>")
            numbers.append(button(f"👤 {number}", f"ip:{days}:0:{row['ip']}"))
        if rows:
            lines += ["", f"Trang {page + 1}/{pages}. Bấm số để xem IP của lượt đó:"]
        text = fit(lines)
        keyboard = [numbers[start:start + 4] for start in range(0, len(numbers), 4)] + pager(view, days, page, pages)
    elif view == "who":
        shown, page, pages = paged(view, people, page)
        text = fit(["<b>👥 Ai đã tải</b>", total, *empty,
                    *(["", f"Trang {page + 1}/{pages}. Bấm một IP để xem đã tải gì:"] if rows else [])])
        keyboard = address_buttons(shown, days) + pager(view, days, page, pages)
    else:
        return address(rows, days, page, ip, now)
    return text, keyboard + footer(view, days)


def address(rows: list, days: int, page: int, ip: str, now: datetime) -> tuple[str, Keyboard]:
    """Everything one address downloaded, or the addresses that start with what was typed."""
    mine = [row for row in rows if row["ip"].lower() == ip.lower()]
    if not mine:
        matches = by_address([row for row in rows if row["ip"].lower().startswith(ip.lower())])
        if len(matches) != 1:
            found = (f"{len(matches)} IP khớp. Bấm một IP để xem:" if matches
                     else f"Không có lượt tải nào trong {PERIODS[days]} qua.")
            text = f"<b>🔎</b> <code>{html.escape(ip)}</code>\n{found}"
            return text, address_buttons(matches[:PAGE_SIZE["who"]], days) + footer("ip", days, ip)
        ip, mine = matches[0]
    # Repeats of one file on one day become one line, at their latest time.
    groups = defaultdict(list)
    for row in mine:
        groups[row["at"][:10], describe(row)].append(row["at"])
    shown, page, pages = paged("ip", list(groups.items()), page)
    lines = [f"{flag(mine)} <code>{html.escape(ip)}</code>", f"<b>{len(mine)}</b> lượt · {PERIODS[days]} qua"]
    last = ""
    for (date, name), times in shown:
        if date != last:
            last = date
            lines += ["", day(date, now)]
        lines.append(f"• {times[0][11:16]} · {html.escape(name)}{f' (×{len(times)})' if len(times) > 1 else ''}")
    if pages > 1:
        lines += ["", f"Trang {page + 1}/{pages}"]
    return fit(lines), pager("ip", days, page, pages, ip) + footer("ip", days, ip)


def footer(view: str, days: int, ip: str = "") -> Keyboard:
    """The period, the other views and the way home, under every download screen."""
    suffix = f":0:{ip}" if view == "ip" else ""
    return [
        [button(f"✅ {name}" if period == days else name, f"{view}:{period}{suffix}") for period, name in PERIODS.items()],
        [button(name, f"{key}:{days}") for key, name in VIEWS.items() if key != view],
        [button("🔎 Tìm IP", "find"), button("⬅️ Menu", "home")],
    ]


def screen(data: str) -> tuple[str, Keyboard] | None:
    """The message and buttons for one button press, or None when the button is not ours."""
    if data == "home":
        return home()
    view, days, page, ip = [*data.split(":", 3), "", "", ""][:4]
    if view not in {*VIEWS, "ip"} or not days.isdigit() or int(days) not in PERIODS:
        return None
    return downloads(view, int(days), int(page) if page.isdigit() else 0, ip)


def call(token: str, method: str, **payload) -> dict:
    """Call the Bot API. Errors never carry the address, which contains the token."""
    try:
        response = requests.post(f"https://api.telegram.org/bot{token}/{method}", json=payload, timeout=20)
        result = response.json()
    except (requests.RequestException, json.JSONDecodeError) as error:
        raise RuntimeError(f"Telegram {method} failed: {type(error).__name__}") from None
    if not result.get("ok"):
        raise RuntimeError(f"Telegram {method} failed: {result.get('description')}")
    return result


def show(token: str, chat_id: str, text: str, keyboard: Keyboard, message_id: int | None = None) -> None:
    """Replace the pressed message, or send a new one when there is none to replace."""
    message = {"chat_id": chat_id, "text": text, "parse_mode": "HTML", "reply_markup": {"inline_keyboard": keyboard}}
    if message_id is not None:
        try:
            call(token, "editMessageText", message_id=message_id, **message)
            return
        except RuntimeError as error:
            if "message is not modified" in str(error):
                return
            print(f"[TG] {error}")
    call(token, "sendMessage", **message)


def register(token: str, chat_id: str) -> None:
    """Fill the Menu button next to the message box."""
    call(token, "setMyCommands", scope={"type": "chat", "chat_id": chat_id},
         commands=[{"command": name, "description": text} for name, text in COMMANDS.items()])
