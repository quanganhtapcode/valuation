"""Short names for downloaded files: ``prices_FPT-VCB_2024-2026``."""
from __future__ import annotations

import re
from calendar import monthrange

MAX_SYMBOLS = 3  # a longer list says little and makes the name unreadable


def period(start: str = "", end: str = "") -> str:
    """Whole years as ``2024-2026``, one whole month as ``2026-12``, other ranges as exact dates."""
    if start[4:] == "-01-01" and end[4:] == "-12-31":
        return years(start[:4], end[:4])
    if start[:7] == end[:7] and start[8:] == "01" and end[8:] == str(monthrange(int(end[:4]), int(end[5:7]))[1]):
        return start[:7]
    return "_".join(dict.fromkeys(filter(None, (start, end))))


def years(start: str, end: str) -> str:
    return "-".join(dict.fromkeys(filter(None, (start, end))))


def file_name(subject: str, symbols: list[str], when: str = "") -> str:
    """Join what is inside, for which symbols and when, without the extension."""
    clean = [re.sub(r"[^A-Z0-9]+", "", symbol.upper()) for symbol in symbols]
    return "_".join(filter(None, (subject, "-".join(clean) if len(clean) <= MAX_SYMBOLS else "", when)))
