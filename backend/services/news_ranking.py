"""Group articles about one event and pick the most newsworthy events."""
from __future__ import annotations

import math
import re
from typing import Any

from backend.services.vci_news_sqlite import news_published_at

_STOPWORDS = {
    'của', 'và', 'tại', 'ở', 'cho', 'các', 'những', 'một', 'với', 'về', 'từ', 'đến', 'để',
    'trong', 'được', 'bị', 'có', 'là', 'này', 'nào', 'gì', 'khi', 'sau', 'hơn', 'gần', 'mức',
    'công', 'ty', 'tập', 'đoàn', 'cổ', 'phiếu', 'ngân', 'hàng', 'doanh', 'nghiệp', 'tỷ',
    'đồng', 'triệu', 'năm', 'việt', 'nam', 'dự', 'kiến', 'muốn', 'thêm', 'bất', 'ngờ',
}
# Upstream sentiment gives awards and sponsored pieces near-perfect scores.
_PROMOTIONAL = re.compile(
    r'\btop\s*\d+|vinh danh|giải thưởng|sao vàng|thương hiệu|ghi danh|diễn đàn|ký kết hợp tác',
    re.IGNORECASE,
)
_SAME_COMPANY_OVERLAP = 0.5
_OTHER_COMPANY_OVERLAP = 0.75
_MIN_SHARED_WORDS = 3


def _symbol(item: dict[str, Any]) -> str:
    return str(item.get('symbol') or '').strip().upper()


def _words(item: dict[str, Any]) -> set[str]:
    title = re.sub(r'^[A-Z0-9]{3,10}:\s*', '', str(item.get('title') or ''))
    return set(re.findall(r'\w+', title.lower())) - _STOPWORDS - {_symbol(item).lower()}


def _overlap(a: set[str], b: set[str]) -> float:
    shared = len(a & b)
    return shared / min(len(a), len(b)) if shared >= _MIN_SHARED_WORDS else 0.0


def _strength(item: dict[str, Any]) -> float:
    """Distance of the 0-10 sentiment score from neutral, scaled to 0-1."""
    try:
        score = float(item.get('score'))
    except (TypeError, ValueError):
        return 0.0
    return abs(score - 5) / 5 if math.isfinite(score) and 0 <= score <= 10 else 0.0


def _published(item: dict[str, Any]) -> float:
    published = news_published_at(item)
    return published.timestamp() if published else 0.0


def _group(items: list[dict[str, Any]]) -> list[list[tuple[dict[str, Any], set[str]]]]:
    groups: list[list[tuple[dict[str, Any], set[str]]]] = []
    for item in items:
        words, symbol = _words(item), _symbol(item)
        matches = [group for group in groups if any(
            _overlap(words, other_words) >= (
                _SAME_COMPANY_OVERLAP if symbol == _symbol(other) else _OTHER_COMPANY_OVERLAP)
            for other, other_words in group)]
        merged = [(item, words)] + [entry for group in matches for entry in group]
        groups = [group for group in groups if not any(group is match for match in matches)]
        groups.append(merged)
    return groups


def rank_stories(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return one article per event, at most one event per company.

    Coverage counts most: an event reported by many articles outranks a lone
    article with an extreme sentiment score.
    """
    stories = []
    for group in _group(items):
        # The article closest to the rest describes the shared event best.
        item, _ = max(group, key=lambda entry: (
            bool(entry[0].get('summary')),
            sum(_overlap(entry[1], words) for _, words in group),
            _published(entry[0]),
        ))
        strength = sum(_strength(entry) for entry, _ in group) / len(group)
        promotional = 2 * sum(bool(_PROMOTIONAL.search(str(entry.get('title') or '')))
                              for entry, _ in group) >= len(group)
        rank = strength + math.log2(len(group)) / 2 - (1 if promotional else 0)
        stories.append((rank, max(_published(entry) for entry, _ in group),
                        {**item, 'coverage': len(group)}))
    stories.sort(key=lambda story: story[:2], reverse=True)

    selected, companies = [], set()
    for _, _, item in stories:
        symbol = _symbol(item)
        if symbol and symbol in companies:
            continue
        companies.add(symbol)
        selected.append(item)
    return selected
