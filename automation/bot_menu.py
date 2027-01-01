"""Button menu of the Telegram bot: who downloaded what, read from the export log.

``automation/excel_updater.py --listen`` owns the bot's only update loop and passes button presses here.
Button data is ``view:days:page:ip``, at most 64 bytes.
"""

from __future__ import annotations

import html
import json
from collections import defaultdict
from datetime import datetime, timedelta

import requests

from automation.earnings_alert import TELEGRAM_SAFE_LENGTH
from automation.export_report import clock, describe, file_lines, load, render

COMMANDS = {
    "menu": "Mở menu",
    "downloads": "Xem ai đã tải gì",
    "status": "Trạng thái cập nhật Excel",
    "update": "Cập nhật Excel Vietcap",
}
PERIODS = {1: "24 giờ", 7: "7 ngày", 30: "30 ngày"}
VIEWS = {"sum": "📊 Tổng hợp", "new": "🕒 Mới nhất", "who": "👥 Theo IP"}
PAGE_SIZE = {"new": 12, "who": 8, "ip": 12}
LINE_LENGTH = 140
HOME = "🤖 <b>Menu</b>\nBạn muốn xem gì?"

Keyboard = list[list[dict[str, str]]]


def button(text: str, data: str) -> dict[str, str]:
    return {"text": text, "callback_data": data}


def home() -> tuple[str, Keyboard]:
    return HOME, [
        [button("📥 Lượt tải", "sum:7"), button("🕒 Mới nhất", "new:7")],
        [button("👥 Ai đã tải", "who:7"), button("⚙️ Trạng thái", "status")],
        [button("🔑 Cập nhật Excel", "send_token")],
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


def place(row) -> str:
    return f" ({html.escape(row['country'])})" if row["country"] else ""


def downloads(view: str, days: int, page: int = 0, ip: str = "", now: datetime | None = None) -> tuple[str, Keyboard]:
    end, span = now or datetime.now(), timedelta(days=days)
    rows = load(end - span, end)
    keyboard: Keyboard = []
    if view == "sum":
        text = render(end - span, end, rows, load(end - 2 * span, end - span))
    elif view == "new":
        shown, page, pages = paged(view, rows[::-1], page)
        lines = [f"<b>🕒 Lượt tải mới nhất, {PERIODS[days]} qua</b>", f"{len(rows)} lượt, trang {page + 1}/{pages}", ""]
        for row in shown:
            lines.append(f"• {clock(row['at'])}: {html.escape(describe(row)[:LINE_LENGTH])}\n"
                         f"   <code>{html.escape(row['ip'])}</code>{place(row)}")
        text, keyboard = fit(lines), pager(view, days, page, pages)
    elif view == "who":
        people = defaultdict(list)
        for row in rows:
            people[row["ip"]].append(row)
        ranked = sorted(people.items(), key=lambda item: -len(item[1]))
        shown, page, pages = paged(view, ranked, page)
        text = (f"<b>👥 Ai đã tải, {PERIODS[days]} qua</b>\n{len(rows)} lượt từ {len(people)} IP, trang {page + 1}/{pages}\n"
                + ("Bấm vào một IP để xem đã tải gì." if rows else "Không có lượt tải nào."))
        keyboard = [[button(f"{address} · {len(files)} lượt", f"ip:{days}:0:{address}")] for address, files in shown]
        keyboard += pager(view, days, page, pages)
    else:
        mine = [row for row in rows if row["ip"] == ip]
        shown, page, pages = paged(view, file_lines(mine), page)
        country = next((place(row) for row in mine if row["country"]), "")
        text = fit([f"<b>👤</b> <code>{html.escape(ip)}</code>{country}",
                    f"{len(mine)} lượt trong {PERIODS[days]} qua, trang {page + 1}/{pages}", "", *shown])
        keyboard = pager(view, days, page, pages, ip)
    suffix = f":0:{ip}" if view == "ip" else ""
    keyboard.append([button(f"✅ {name}" if period == days else name, f"{view}:{period}{suffix}")
                     for period, name in PERIODS.items()])
    keyboard.append([button(name, f"{key}:{days}") for key, name in VIEWS.items() if key != view])
    return text, keyboard + back_home()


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
