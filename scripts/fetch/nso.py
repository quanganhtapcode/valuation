"""Figures of Vietnam's statistics office: GDP, industrial output, CPI, visitors, transport and investment from the workbook
with each monthly report, and trade by partner country from one workbook a year.

Each report revises the month or quarter before, so later reports replace earlier figures.
"""
from __future__ import annotations

from calendar import monthrange
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from html import unescape
import io
import logging
from pathlib import Path
import re
import sys
import unicodedata
import warnings

from openpyxl import load_workbook
import requests
import xlrd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from backend.services.macro_detail import slug  # noqa: E402

LOGGER = logging.getLogger(__name__)
REPORTS = 'https://www.nso.gov.vn/bao-cao-tinh-hinh-kinh-te-xa-hoi-hang-thang/'
FIRST = (2023, 9)  # month the first report used came out; SSI Research's workbook covers the time before
MAX_PAGES = 12
TRADE = 'https://www.nso.gov.vn/xuat-nhap-khau/'
FIRST_TRADE_YEAR = 2021

# Code and the start of its row name, in the order of the tables.
SECTORS = '''AGRI nong-lam-nghiep | FARMING nong-nghiep | FORESTRY lam-nghiep | FISHERY thuy-san | INDUSTRY cong-nghiep-va-xay-dung
| INDUSTRY_ONLY cong-nghiep | MINING khai-khoang | MANUF cong-nghiep-che-bien | ELEC san-xuat-va-phan-phoi-dien | WATER cung-cap-nuoc
| BUILDING xay-dung | SERVICES dich-vu | TRADE ban-buon | TRANSPORT van-tai | HOTEL_FOOD dich-vu-luu-tru | ICT thong-tin
| FINANCE hoat-dong-tai-chinh | PROPERTY hoat-dong-kinh-doanh-bat-dong-san | SCIENCE hoat-dong-chuyen-mon | ADMIN hoat-dong-hanh-chinh
| STATE hoat-dong-cua-dang | EDUCATION giao-duc | HEALTH y-te | ARTS nghe-thuat | OTHER hoat-dong-dich-vu-khac
| HOUSEHOLDS hoat-dong-lam-thue | TAX thue-san-pham'''
INDUSTRIES = '''MINING khai-khoang | COAL khai-thac-than | OIL_GAS khai-thac-dau-tho | METAL_ORE khai-thac-quang | OTHER_MINING khai-khoang-khac
| MINING_SERVICES hoat-dong-dich-vu-ho-tro | MANUF cong-nghiep-che-bien | FOOD san-xuat-che-bien-thuc-pham | DRINKS san-xuat-do-uong
| TOBACCO san-xuat-san-pham-thuoc-la | TEXTILES det | GARMENTS san-xuat-trang-phuc | LEATHER san-xuat-da | WOOD che-bien-go
| PAPER san-xuat-giay | PRINTING in- | REFINING san-xuat-than-coc | CHEMICALS san-xuat-hoa-chat | PHARMA san-xuat-thuoc
| RUBBER_PLASTIC san-xuat-san-pham-tu-cao-su | MINERALS san-xuat-san-pham-tu-khoang | METALS san-xuat-kim-loai
| METAL_PRODUCTS san-xuat-san-pham-tu-kim-loai | ELECTRONICS san-xuat-san-pham-dien-tu | ELECTRICAL san-xuat-thiet-bi-dien
| MACHINERY san-xuat-may-moc | CARS san-xuat-xe | VEHICLES san-xuat-phuong-tien | FURNITURE san-xuat-giuong
| OTHER_MANUF cong-nghiep-che-bien-che-tao-khac | REPAIR sua-chua | ELEC san-xuat-va-phan-phoi-dien | WATER_WASTE cung-cap-nuoc
| WATER khai-thac-xu-ly-va-cung-cap-nuoc | SEWAGE thoat-nuoc | WASTE hoat-dong-thu-gom'''
# With the weights of the baskets of 2019 and 2024, in %. The second: nso.gov.vn/wp-content/uploads/2026/01/DVG_Infographics-CPI-1.pdf
ITEMS = '''FOOD_ALL hang-an 33.56 35.82 | GRAINS luong-thuc 3.67 4.15 | FOODSTUFF thuc-pham 21.28 22.32 | EATING_OUT an-uong 8.61 9.35
| DRINKS do-uong 2.73 1.75 | CLOTHES may-mac 5.70 3.52 | HOUSING nha-o 18.82 22.70 | APPLIANCES thiet-bi 6.74 5.14
| HEALTH thuoc 5.39 4.66 | HEALTH_SERVICES dich-vu-y-te 4.11 3.12 | TRAFFIC giao-thong 9.67 9.98
| TELECOM (buu-chinh|thong-tin) 3.14 3.74 | EDUCATION giao-duc 6.17 5.97 | SCHOOLING dich-vu-giao-duc 5.45 5.32
| CULTURE van-hoa 4.55 3.14 | OTHER (hang-hoa|do-dung)-va-dich-vu-khac 3.53 3.58'''


VISITORS = '''AIR duong-hang-khong|duong-khong | SEA duong-bien | ROAD duong-bo | ASIA chau-a$ | CN .*trung-(hoa|quoc)$ | KR han-quoc | JP nhat-ban
| TW dai-loan | MY ma-lai | TH thai-lan | SG xin-ga-po | KH cam-pu-chia | PH phi-li-pin | LA lao$ | ID in-do | IN an-do | AMERICAS chau-my$
| US (hoa-ky|my$) | CA ca-na-da | EUROPE chau-au$ | RU .*nga$ | GB .*anh$ | FR phap$ | DE duc$ | ES tay-ban-nha | NL ha-lan | IT i-ta-li
| SE thuy-dien | DK dan-mach | CH thuy-s[iy]$ | BE bi$ | NO na-uy | OCEANIA chau-uc$ | AU ox-tray | NZ niu-di | AFRICA chau-phi$'''
MODES = '''TOTAL ii-luan-chuyen | DOMESTIC trong-nuoc | ABROAD ngoai-nuoc | RAIL duong-sat | SEA duong-bien | RIVER duong-thuy | ROAD duong-bo
| AIR (duong-)?hang-khong'''

CAPITAL = '''STATE_BUDGET von-dau-tu-thuoc-ngan-sach | STATE_LOANS von-tin-dung | STATE_OTHER_LOANS von-vay
| STATE_FIRMS von-dau-tu-cua-doanh-nghiep-nha-nuoc | PRIVATE von-dau-tu-cua-dan-cu | FDI von-dau-tu-truc-tiep-nuoc-ngoai
| OTHER von-huy-dong-khac'''
# Whole names here: many countries, and "My" begins others.
PARTNERS = {'US': 'my|hoa-ky', 'CN': '(chnd-)?trung-(hoa|quoc)', 'EU': 'eu(27)?', 'JP': 'nhat-ban', 'KR': 'han-quoc', 'ASEAN': 'asean',
            'TW': 'dai-loan', 'HK': '.*hong-cong.*', 'IN': 'an-do'}

SECTOR_ROWS, INDUSTRY_ROWS, ITEM_ROWS, VISITOR_ROWS, MODE_ROWS, CAPITAL_ROWS = (
    [part.split() for part in re.split(r'\s\|\s', text)] for text in (SECTORS, INDUSTRIES, ITEMS, VISITORS, MODES, CAPITAL))
WEIGHTS = {year: {code: float(row[index]) for code, _, *row in ITEM_ROWS} for index, year in enumerate((2019, 2024))}
SYMBOLS = tuple('NSO:VN_' + name for name in (
    'GDP_TOTAL_VND', *(f'GDP_{code}_{kind}' for code, _ in SECTOR_ROWS for kind in ('YOY', 'YTD', 'VND')),
    *(f'IIP_{code}_{kind}' for code, _ in INDUSTRY_ROWS for kind in ('YOY', 'YTD')),
    *(f'CPI_{code}_{kind}' for code, *_ in ITEM_ROWS for kind in ('YOY', 'WEIGHT')),
    *(f'TOURISTS_{code}' for code, _ in VISITOR_ROWS),
    *(f'{kind}_{code}' for kind in ('PASSENGERS', 'FREIGHT') for code, _ in MODE_ROWS),
    *(f'INVEST_{code}' for code, _ in CAPITAL_ROWS),
    *(f'{kind}_{code}' for kind in ('EXP', 'IMP') for code in PARTNERS),
    'ELEC_OUTPUT', 'OIL_OUTPUT', 'STATE_INVEST_YTD', 'UNEMPLOYED', 'RETAIL_REAL_YTD',
))

Table = list[tuple[str, dict[int, float]]]
Points = dict[tuple[str, str], float]  # (symbol, date)


def _number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _end(year: int, month: int) -> str:
    return date(year, month, monthrange(year, month)[1]).isoformat()


def read_table(rows: list[tuple], first: str) -> tuple[dict[int, str], Table]:
    """The wording above each column, and (row name, {column: figure}) from the row called ``first`` on."""
    table: Table = []
    heads: dict[int, str] = {}
    for row in rows:
        names = [slug(value) for value in row if isinstance(value, str)]
        figures = {column: float(value) for column, value in enumerate(row) if _number(value)}
        if table or (names and names[0].startswith(first) and figures):
            if names and figures:
                table.append((names[-1], figures))
            continue
        for column, value in enumerate(row):
            if value is not None:
                heads[column] = f"{heads.get(column, '')}-{slug(str(value))}"
    if not table:
        raise ValueError(f'No row {first}')
    return heads, table


def pick(table: Table, names: list[list[str]]) -> Iterator[tuple[str, dict[int, float]]]:
    """(code, figures) of the named rows, which must all be there in this order."""
    position = 0
    for code, start, *_ in names:
        while position < len(table) and not re.match(start, table[position][0]):
            position += 1
        if position == len(table):
            raise ValueError(f'No row {start}')
        yield code, table[position][1]
        position += 1


def _growth(index: float) -> float:
    if not 1 < index < 1000:
        raise ValueError(f'{index} is no index against 100')
    return round(index - 100, 6)


QUARTERS = {'i': 3, 'ii': 6, 'iii': 9, 'iv': 12}


def quarter_columns(heads: dict[int, str]) -> tuple[dict[int, str], dict[int, tuple[str, str]]]:
    """{column: date} of a quarter's amounts, and {column: (YOY or YTD, date)} of the percentages to their right."""
    split = min((column for column, head in heads.items() if 'so-voi-cung-ky' in head or 'co-cau' in head), default=None)
    amounts, changes = {}, {}
    for column, head in heads.items():
        quarter = re.search(r'quy-(iv|i{1,3})-nam-(\d{4})', head)
        so_far = re.search(r'(?:(6|9)-thang|ca)-nam-(\d{4})', head)
        if split is None or not (quarter or so_far):
            continue
        day = _end(int(quarter[2]), QUARTERS[quarter[1]]) if quarter else _end(int(so_far[2]), int(so_far[1] or 12))
        if column >= split:
            changes[column] = ('YOY' if quarter else 'YTD', day)
        elif quarter:
            amounts[column] = day
    return amounts, changes


def read_gdp(sheets: list[list[tuple]]) -> Points:
    points: Points = {}
    for rows in sheets:
        heads, table = read_table(rows, 'tong-so')
        title = slug(' '.join(str(value) for value in rows[0] if value))
        first_quarter = re.search(r'quy-i-nam-(\d{4})', title)
        if first_quarter:  # one table with both prices
            day = _end(int(first_quarter[1]), 3)
            amounts = {min(column for column, head in heads.items() if 'hien-hanh' in head): day}
            growth = next(column for column, head in heads.items() if 'toc-do-tang' in head)
            # Growth here is the change itself, not an index.
            changes, shift = {growth: ('YOY', day), -growth: ('YTD', day)}, 100
        else:
            amounts, changes = quarter_columns(heads)
            amounts, changes = (amounts, {}) if 'hien-hanh' in title else ({}, changes)
            shift = 0
        if not amounts and not changes:
            raise ValueError('GDP columns changed')
        if amounts:
            points.update({('NSO:VN_GDP_TOTAL_VND', day): table[0][1][column] for column, day in amounts.items()})
        for code, figures in pick(table, SECTOR_ROWS):
            points.update({(f'NSO:VN_GDP_{code}_VND', day): figures[column] for column, day in amounts.items()})
            points.update({(f'NSO:VN_GDP_{code}_{kind}', day): _growth(figures[abs(column)] + shift)
                           for column, (kind, day) in changes.items()})
    return points


def read_iip(rows: list[tuple]) -> Points:
    heads, table = read_table(rows, 'toan-nganh')
    columns = {}
    for column, head in heads.items():
        month = re.search(r'thang-(\d+)-nam-(\d{4})-so-voi-cung-ky', head)
        so_far = re.search(r'(\d+)-thang-nam-(\d{4})-so-voi-cung-ky', head)
        quarter = re.search(r'quy-(iv|i{1,3})-nam-(\d{4})-so-voi-cung-ky', head)
        year = re.search(r'nam-(\d{4})-so-voi-nam-\d{4}', head)
        if month:
            columns[column] = ('YOY', int(month[2]), int(month[1]))
        elif so_far:
            columns[column] = ('YTD', int(so_far[2]), int(so_far[1]))
        elif quarter:
            columns[column] = ('YTD', int(quarter[2]), QUARTERS[quarter[1]])
        elif year:
            columns[column] = ('YTD', int(year[1]), 12)
    if 'YOY' not in {kind for kind, *_ in columns.values()}:
        raise ValueError('IIP columns changed')
    points: Points = {}
    for code, figures in pick(table, INDUSTRY_ROWS):
        for column, (kind, year, month) in columns.items():
            if column not in figures:
                continue
            points[f'NSO:VN_IIP_{code}_{kind}', _end(year, month)] = _growth(figures[column])
            if month == 1 and len(columns) == 1:  # the January report
                points[f'NSO:VN_IIP_{code}_YTD', _end(year, month)] = _growth(figures[column])
    return points


def read_cpi(rows: list[tuple]) -> Points:
    heads, table = read_table(rows, 'chi-so-gia-tieu-dung')
    found = next((match for head in heads.values()
                  if (match := re.search(r'thang-(\d+)-nam-(\d{4})-so-voi-ky-goc-(?:nam-)?(\d{4})', head))), None)
    if not found:
        raise ValueError('CPI columns changed')
    month, year, base = map(int, found.groups())
    column = next(column for column, head in heads.items() if re.search(rf'thang-0?{month}-nam-{year - 1}$', head))
    if base not in WEIGHTS:
        raise ValueError(f'No CPI weights for the basket of {base}')
    points: Points = {}
    for code, figures in pick(table, ITEM_ROWS):
        points[f'NSO:VN_CPI_{code}_YOY', _end(year, month)] = _growth(figures[column])
        points[f'NSO:VN_CPI_{code}_WEIGHT', _end(year, month)] = WEIGHTS[base][code]
    return points


def month_columns(heads: dict[int, str]) -> dict[int, str]:
    """{column: date} of the amounts of one month; not the totals since January, nor the changes."""
    return {column: _end(int(month[2]), int(month[1])) for column, head in heads.items()
            if (month := re.search(r'(?<!\d-)thang-(\d+)-nam-(\d{4})$', head)) and 'so-voi' not in head}


def read_visitors(rows: list[tuple]) -> Points:
    """In thousands. The month before is there too, sometimes revised."""
    heads, table = read_table(rows, 'tong-so')
    columns = month_columns(heads)
    if not columns:
        raise ValueError('Visitor columns changed')
    points: Points = {}
    missing = []
    for code, start in VISITOR_ROWS:  # countries change places, and a few came into the table later
        figures = next((figures for name, figures in table if re.match(start, name)), None)
        if figures is None:
            missing.append(code)
            continue
        points.update({(f'NSO:VN_TOURISTS_{code}', day): figures[column] / 1000 for column, day in columns.items() if column in figures})
    if len(missing) > 3:
        raise ValueError(f'No rows for visitors {missing}')
    return points


def read_transport(rows: list[tuple], kind: str) -> Points:
    """Million passenger-kilometres or tonne-kilometres, the second half of the table."""
    heads, table = read_table(rows, 'i-van-chuyen')
    columns = month_columns(heads)
    if not columns:
        raise ValueError('Transport columns changed')
    return {(f'NSO:VN_{kind}_{code}', day): figures[column]
            for code, figures in pick(table, MODE_ROWS) for column, day in columns.items() if column in figures}


def read_investment(rows: list[tuple]) -> Points:
    """Billion dong in a quarter, by source of capital."""
    heads, table = read_table(rows, 'tong-so')
    amounts, _ = quarter_columns(heads)
    if not amounts:
        raise ValueError('Investment columns changed')
    capital = dict(pick(table, CAPITAL_ROWS))
    for column in amounts:
        total = table[0][1][column]
        if abs(sum(figures[column] for figures in capital.values()) - total) > total * 0.01:
            raise ValueError('Investment by source does not add up to the total')
    return {(f'NSO:VN_INVEST_{code}', day): round(figures[column] * 1000, 6) for code, figures in capital.items() for column, day in amounts.items()}


def read_partners(rows: list[list], year: int) -> Points:
    """Million dollars a month; the table is in thousands, with exports and imports side by side for each month."""
    top = next((index for index, row in enumerate(rows) if slug(str(row[0])).startswith('khoi-nuoc')), None)
    if top is None:
        raise ValueError('No table of partners')
    months = {column: int(month[1]) for column, value in enumerate(rows[top])
              if (month := re.fullmatch(r'thang-0?(\d+)', slug(str(value))))}
    kinds = [slug(str(value)) for value in rows[top + 1]]
    if not months or any(kinds[column:column + 2] != ['xuat-khau', 'nhap-khau'] for column in months):
        raise ValueError('Partner columns changed')
    named = {slug(str(row[0] or row[1])): row for row in rows[top + 2:]}
    points: Points = {}
    for code, pattern in PARTNERS.items():
        row = next((row for name, row in named.items() if re.fullmatch(pattern, name)), None)
        if row is None:
            raise ValueError(f'No row for partner {code}')
        for column, month in months.items():
            for shift, kind in enumerate(('EXP', 'IMP')):
                if _number(row[column + shift]) and row[column + shift] > 0:
                    points[f'NSO:VN_{kind}_{code}', _end(year, month)] = round(row[column + shift] / 1000, 6)
    return points


BARRELS = 7.33  # in a tonne of crude oil


def read_products(rows: list[tuple]) -> Points:
    """Electricity in GWh and crude oil in thousand barrels a day."""
    heads, _ = read_table(rows, 'than-')
    columns = month_columns(heads)
    named = {slug(str(row[0])): row for row in rows if row and row[0]}
    if not columns:
        raise ValueError('Product columns changed')
    points: Points = {}
    for code, name, unit in (('ELEC', 'dien-san-xuat', 'ty-kwh'), ('OIL', 'dau-mo-tho-khai-thac', None)):
        if name not in named or (unit and slug(str(named[name][1])) != unit):
            raise ValueError(f'No row {name} in the usual unit')
        for column, day in columns.items():
            if _number(value := named[name][column]):
                points[f'NSO:VN_{code}_OUTPUT', day] = round(value * 1000 if code == 'ELEC' else value * BARRELS / int(day[8:]), 6)
    return points


def read_state_budget(rows: list[tuple]) -> Points:
    """Billion dong invested from the state budget since January."""
    heads, table = read_table(rows, 'tong-so')
    totals = {}
    for column, head in heads.items():
        if 'so-voi' in head or 'ke-hoach' in head or column not in table[0][1]:
            continue
        so_far = re.search(r'(?<!\d)(\d+)-thang(?:-dau)?-nam-(\d{4})$', head)
        quarter = re.search(r'quy-i-nam-(\d{4})$', head)
        january = re.search(r'thang-0?1-nam-(\d{4})$', head)
        year = re.search(r'^-?(?:uoc-tinh-)?(?:ca-)?nam-(\d{4})$', head)
        found = (so_far and (int(so_far[2]), int(so_far[1]))) or (quarter and (int(quarter[1]), 3)) \
            or (january and (int(january[1]), 1)) or (year and (int(year[1]), 12))
        if found:
            totals[_end(*found)] = table[0][1][column]
    if not totals:
        raise ValueError('State budget columns changed')
    # The February report also has January, by itself.
    return {('NSO:VN_STATE_INVEST_YTD', max(totals)): totals[max(totals)]}


def read_unemployed(rows: list[tuple]) -> Points:
    """Million people: the labour force less those with work."""
    heads, table = read_table(rows, 'luc-luong-lao-dong')
    working = next((figures for name, figures in table if name.startswith('lao-dong-co-viec-lam')), None)
    quarters = {column: _end(int(quarter[2]), QUARTERS[quarter[1]]) for column, head in heads.items()
                if (quarter := re.search(r'quy-(iv|i{1,3})-nam-(\d{4})$', head))}
    if not quarters or not working:
        raise ValueError('Labour table changed')
    return {('NSO:VN_UNEMPLOYED', day): round((table[0][1][column] - working[column]) / 1000, 6)
            for column, day in quarters.items() if column in working and column in table[0][1]}


def read_real_retail(page: str, day: str) -> Points:
    """Growth of retail sales since January without price rises, which only the text of the report gives."""
    text = unicodedata.normalize('NFC', unescape(re.sub(r'<[^>]+>', ' ', page)))
    text = re.sub(r'\s+', ' ', text.replace('\xad', ''))
    found = re.findall(r'dịch vụ tiêu dùng(?:(?!dịch vụ tiêu dùng).){0,260}?loại trừ yếu tố giá (tăng|giảm) (\d+(?:,\d+)?)%', text)
    if not found:
        raise ValueError('No retail growth without price rises')
    direction, value = found[-1]  # the month comes before the total since January
    return {('NSO:VN_RETAIL_REAL_YTD', day): float(value.replace(',', '.')) * (1 if direction == 'tăng' else -1)}


TITLES = {'visitors': 'khach-quoc-te-den-viet-nam', 'PASSENGERS': 'van-tai-hanh-khach', 'FREIGHT': 'van-tai-hang-hoa',
          'products': 'mot-so-san-pham-chu-yeu', 'budget': 'von-dau-tu-thuc-hien-tu-nguon-ngan-sach', 'labour': 'mot-so-chi-tieu-(ve-)?lao-dong',
          'investment': 'von-dau-tu-(phat-trien-toan-xa-hoi|thuc-hien-toan-xa-hoi)'}


# Their absence does not hold back the rest of a report.
EXTRA = {'products': read_products, 'budget': read_state_budget, 'labour': read_unemployed}


def read_report(content: bytes, page: str = '') -> Points:
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        book = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        found: dict[str, list[list[tuple]]] = {'gdp': [], 'iip': [], 'cpi': []}
        titled: dict[str, list[tuple]] = {}
        for sheet in book:
            name = re.match(r'\d+-(gdp|iip|cpi)(?!.*quy)', slug(sheet.title))
            if name:
                found[name[1]].append(list(sheet.iter_rows(values_only=True)))
                continue
            title = slug(' '.join(str(value) for row in sheet.iter_rows(max_row=1, values_only=True) for value in row if value))
            for key, start in TITLES.items():
                if re.match(rf'\d+-{start}(?!.*quy)', title):
                    titled[key] = list(sheet.iter_rows(values_only=True))
    if len(found['iip']) != 1 or len(found['cpi']) != 1:
        raise ValueError('No sheet for industrial output or CPI')
    # Like GDP, investment comes once a quarter.
    if missing := TITLES.keys() - EXTRA.keys() - titled.keys() - (set() if found['gdp'] else {'investment'}):
        raise ValueError(f'No sheet for {sorted(missing)}')
    extra: Points = {}
    iip = read_iip(found['iip'][0])
    month = max(day for symbol, day in iip if symbol.endswith('_YOY'))
    jobs = [(key, lambda key=key: EXTRA[key](titled[key])) for key in EXTRA if key in titled]
    if page:
        jobs.append(('real retail growth', lambda: read_real_retail(page, month)))
    for name, job in jobs:
        try:
            extra.update(job())
        except (ValueError, KeyError, IndexError) as exc:
            LOGGER.warning('%s of %s left out: %r', name, month, exc)
    return {**extra, **read_gdp(found['gdp']), **iip, **read_cpi(found['cpi'][0]), **read_visitors(titled['visitors']),
            **(read_investment(titled['investment']) if 'investment' in titled else {}),
            **{point: value for kind in ('PASSENGERS', 'FREIGHT') for point, value in read_transport(titled[kind], kind).items()}}


def report_links(get, since: tuple[int, int]) -> list[str]:
    """Pages of the reports that came out in or after the month ``since``, oldest first."""
    links: dict[str, tuple[int, int]] = {}
    for page in range(1, MAX_PAGES + 1):
        found = re.findall(r'https://www\.nso\.gov\.vn/[^"\' ]*/(20\d\d)/(\d\d)/(bao-cao-tinh-hinh-kinh-te-xa-hoi[^"\' /]+)',
                           text := get(REPORTS, params={'paged': page}).text)
        urls = re.findall(r'https://www\.nso\.gov\.vn/[^"\' ]*/20\d\d/\d\d/bao-cao-tinh-hinh-kinh-te-xa-hoi[^"\' /]+/?', text)
        months = [(int(year), int(month)) for year, month, _ in found]
        links.update({url: month for url, month in zip(urls, months) if month >= since})
        if not months or min(months) < since:
            break
    return list(reversed(links))


def _download(link: str, get) -> tuple[bytes, str]:
    page = get(link).text
    files = list(dict.fromkeys(re.findall(r'href="(https://www\.nso\.gov\.vn/[^"]+\.xlsx)"', page)))
    if len(files) != 1:
        raise ValueError(f'{len(files)} workbooks on the page')
    return get(files[0], timeout=60).content, page


def fetch_trade(first: int, get) -> Points:
    """Trade by partner from ``first`` on; each year's workbook is replaced as months are added."""
    links: dict[int, str] = {}
    for page in range(1, MAX_PAGES + 1):
        found = re.findall(r'(https://www\.nso\.gov\.vn/[^"\' ]*/so-lieu-xuat-nhap-khau-cac-thang-nam-(20\d\d)/)',
                           get(TRADE, params={'paged': page}).text)
        links.update({int(year): link for link, year in found if int(year) >= first})
        if first in links or not found:
            break
    points: Points = {}
    for year, link in sorted(links.items()):
        files = list(dict.fromkeys(re.findall(r'href="(https://www\.nso\.gov\.vn/[^"]+/V03-[^"]+\.xls)"', get(link).text)))
        if len(files) != 1:
            raise ValueError(f'{len(files)} workbooks of trade by partner in {year}')
        sheet = xlrd.open_workbook(file_contents=get(files[0], timeout=60).content).sheet_by_index(0)
        points.update(read_partners([sheet.row_values(index) for index in range(sheet.nrows)], year))
    if not points:
        raise ValueError('No workbook of trade by partner')
    return points


def fetch(saved: tuple[date, date] | None, get) -> dict[str, list[tuple[str, float]]]:
    since = FIRST
    if saved:  # reaches back over a quarter, for the revisions
        months = saved[1].year * 12 + saved[1].month - 1 - 2
        since = (months // 12, months % 12 + 1)
    points: Points = {}
    reports = report_links(get, since)
    read = 0
    with ThreadPoolExecutor(max_workers=3) as pool:  # oldest first, so revisions win
        jobs = [(link, pool.submit(_download, link, get)) for link in reports]
        for link, job in jobs:
            try:
                points.update(read_report(*job.result()))
                read += 1
            except (ValueError, KeyError, StopIteration) as exc:
                LOGGER.warning('%s left out: %r', link, exc)
    if not read:
        raise ValueError(f'None of {len(reports)} reports could be read')
    try:  # last year's figures are still revised this year
        points.update(fetch_trade(max(FIRST_TRADE_YEAR, since[0] - 1) if saved else FIRST_TRADE_YEAR, get))
    except (ValueError, KeyError, IndexError, xlrd.XLRDError, requests.RequestException) as exc:
        LOGGER.warning('Trade by partner left out: %r', exc)
    series: dict[str, list[tuple[str, float]]] = {}
    for (symbol, day), value in sorted(points.items()):
        series.setdefault(symbol, []).append((day, value))
    return series
