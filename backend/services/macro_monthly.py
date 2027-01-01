"""Monthly Vietnam report from the same standardized series as macro downloads."""
from contextlib import closing
import math
from pathlib import Path
import sqlite3

from backend.services.macro_series import GROUP_NAMES, SERIES

OVERVIEW = (
    'VN_CPI_YOY', 'VN_CPI_CORE_YOY', 'VN_PMI', 'VN_IIP_YOY', 'VN_RETAIL',
    'VN_TOURISTS', 'VN_EXPORTS', 'VN_IMPORTS', 'VN_TRADE_BALANCE', 'VN_FDI',
    'VN_FDI_REG', 'VN_CREDIT_CALC_YTD', 'VN_M2', 'VN_REFI_RATE',
)
GROUPS = {'overview': ('Tổng quan', 'Overview')}
BY_GROUP = {'overview': OVERVIEW}
for key, labels in GROUP_NAMES.items():
    codes = tuple(code for code, item in SERIES.items()
                  if code.startswith('VN_') and item.frequency == 'M' and item.group == key)
    if codes:
        GROUPS[key] = labels
        BY_GROUP[key] = codes


# Download groups also include daily and quarterly indicators.
GROUPS.update({
    'prices': ('CPI, lạm phát và giá xăng', 'CPI, inflation and petrol prices'),
    'rates': ('Lãi suất điều hành', 'Policy rates'),
    'invest': ('Chi tiết vốn FDI đăng ký', 'Registered FDI breakdown'),
    'trade': ('Thương mại và FDI', 'Trade and FDI'),
    'money': ('Tiền tệ, tín dụng và thị trường vốn', 'Money, credit and capital markets'),
})


def monthly_report(path: str, group: str) -> dict:
    items = []
    with closing(sqlite3.connect(Path(path).resolve().as_uri() + '?mode=ro', uri=True)) as db:
        for code in BY_GROUP[group]:
            series = SERIES[code]
            rows = db.execute(
                'SELECT date, close, source FROM macro_series WHERE symbol = ? ORDER BY date',
                (code,),
            )
            values, sources = {}, set()
            for date, value, source in rows:
                if math.isfinite(value):
                    values[date[:7]] = value
                    sources.add(source)
            if values:
                items.append({
                    'code': code, 'name': [series.vi.removesuffix(' · tháng'),
                                          series.en.removesuffix(' · monthly')],
                    'unit': series.unit, 'values': values, 'sources': sorted(sources),
                    'latest': max(values),
                })
    return {'groups': [{'id': key, 'label': label} for key, label in GROUPS.items()],
            'items': items}
