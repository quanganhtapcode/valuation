"""Rebuild the small fonts embedded in the PDF valuation report.

Run after changing Chinese text in the report, the theses, the sector names or
the valuation tab wording: the Chinese files only hold the characters used there.

    pip install fonttools
    python scripts/report-fonts.py Manrope[wght].ttf NotoSansSC[wght].ttf

Both sources are on github.com/google/fonts under the SIL Open Font License.
"""
import os
import re
import sys
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ROOT = Path(__file__).resolve().parent.parent
ASSETS = Path(os.environ.get('REPORT_ASSETS', ROOT.parent / 'reports'))
OUT = ASSETS / 'fonts'
CHINESE_SOURCES = ['lib/stock/report/text.ts', 'lib/stock/sectors.ts', 'lib/i18n/translations.ts']
LATIN = [*range(0x20, 0x7F), *range(0xA0, 0x250), *range(0x300, 0x36F), *range(0x1EA0, 0x1F00),
         *range(0x2010, 0x2028), 0x03B2, 0x2030, 0x20AB, 0x2190, 0x2192, 0x2212, 0x221A, 0x2248, 0x2264, 0x2265, *range(0x2080, 0x208A), 0xD7, 0xF7]


def save(source: str, weight: int, codes: list[int], name: str) -> None:
    font = instancer.instantiateVariableFont(TTFont(source), {'wght': weight})
    options = subset.Options(layout_features=[], hinting=False, notdef_outline=True, name_IDs=['*'])
    cutter = subset.Subsetter(options)
    cutter.populate(unicodes=codes)
    cutter.subset(font)
    path = OUT / f'{name}.ttf'
    font.save(path)
    print(path.name, f'{path.stat().st_size / 1024:.0f} KB')


def main() -> None:
    latin, chinese = sys.argv[1:3]
    OUT.mkdir(parents=True, exist_ok=True)
    files = [ROOT / 'src' / source for source in CHINESE_SOURCES] + sorted((ASSETS / 'thesis').glob('*.json'))
    text = ''.join(file.read_text(encoding='utf-8') for file in files)
    han = sorted({ord(char) for char in re.findall(r'[\u3000-\u9fff\uff00-\uffef]', text)})
    for style, weight in (('regular', 400), ('bold', 700)):
        save(latin, weight, LATIN, f'report-{style}')
        save(chinese, weight, han, f'report-cn-{style}')


if __name__ == '__main__':
    main()
