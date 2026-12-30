"""Compare and translate figures between Vietnamese and English news text."""
from __future__ import annotations

import re

_SCALES = {
    'nghìn tỷ': 1e12, 'ngàn tỷ': 1e12, 'nghìn tỉ': 1e12, 'ngàn tỉ': 1e12,
    'triệu tỷ': 1e15, 'tỷ': 1e9, 'tỉ': 1e9, 'triệu': 1e6, 'nghìn': 1e3, 'ngàn': 1e3,
    'trillion': 1e12, 'billion': 1e9, 'million': 1e6, 'thousand': 1e3,
}
_NUMBER = re.compile(
    r'(?P<number>\d+(?:[.,]\d+)*)'
    r'(?:\s*(?P<percent>%|percent\b|phần trăm\b)|[\s-]*(?P<scale>'
    + '|'.join(sorted(_SCALES, key=len, reverse=True)) + r')\b)?',
    re.IGNORECASE,
)
_ROMAN_QUARTER = re.compile(r'\bquý\s+(IV|I{1,3})\b', re.IGNORECASE)
_VND = re.compile(
    r'(?P<number>\d+(?:[.,]\d+)*)\s*(?P<scale>(?:nghìn |ngàn |triệu )?(?:tỷ|tỉ)|triệu)\s+đồng',
    re.IGNORECASE)


def _value(number: str, english: bool) -> float:
    """Vietnamese groups thousands with a dot (some publishers use a comma)."""
    if english:
        return float(re.sub(r'\.(?=.*\.)', '', number.replace(',', '')))
    parts = re.split(r'[.,]', number)
    if len(parts) == 1 or all(len(part) == 3 for part in parts[1:]):
        return float(''.join(parts))
    return float(''.join(parts[:-1]) + '.' + parts[-1])


def _figures(text: str, english: bool) -> dict[tuple[str, float], str]:
    """Map each (kind, value) to the text it was read from."""
    text = re.sub(r'[\u00a0\u2009\u202f]', ' ', text).replace('\u2011', '-')
    figures = {}
    for match in _NUMBER.finditer(text):
        scale = _SCALES[match['scale'].lower()] if match['scale'] else 1
        value = float(f"{_value(match['number'], english) * scale:.10g}")
        figures['%' if match['percent'] else '', value] = match[0]
    return figures


def unsupported_figures(text: str, evidence: str, *, english: bool) -> list[str]:
    """Figures in text whose magnitude is absent from the Vietnamese evidence."""
    known = set(_figures(evidence, english=False))
    known |= {('', {'I': 1.0, 'II': 2.0, 'III': 3.0, 'IV': 4.0}[quarter.upper()])
              for quarter in _ROMAN_QUARTER.findall(evidence)}
    return [raw for figure, raw in _figures(text, english).items() if figure not in known]


def english_amounts(text: str) -> dict[str, str]:
    """Translate each VND amount, e.g. 20.000 tỷ đồng to VND 20 trillion."""
    amounts = {}
    for match in _VND.finditer(text):
        value = _value(match['number'], english=False) * _SCALES[match['scale'].lower()]
        for name, size in (('trillion', 1e12), ('billion', 1e9), ('million', 1e6)):
            if value >= size:
                amounts[match[0]] = f'VND {value / size:.10g} {name}'
                break
    return amounts
