"""Bounded, read-only exports of public market datasets."""
from __future__ import annotations

import csv
import io
import logging
import os
import re
import sqlite3
import time
from dataclasses import dataclass
from functools import partial
from datetime import date, timedelta
from pathlib import Path
from typing import Callable

from flask import Blueprint, jsonify, request, send_file

from backend.db import db_file
from backend.services.export_labels import LABELS, language, localized
from backend.services.file_name import file_name, period
from backend.services.macro_series import ALIASES as MACRO_ALIASES, SERIES as MACRO_SERIES
from backend.services.macro_workbook import write_macro_workbook
from backend.services.market_workbook import write_market_workbook
from backend.services.stata_export import write_stata
from backend.market_standard import projection, select_columns
from backend.db import read_connection
from backend.routes.downloads import deliver_export, rate_limit_download

logger = logging.getLogger(__name__)
market_exports_bp = Blueprint("market_exports", __name__, url_prefix="/api/exports")
MAX_ROWS = 100_000
MAX_EXCEL_DAYS = 366
ROOT = Path(__file__).resolve().parents[2]


@market_exports_bp.after_request
def no_export_cache(response):
    response.headers['Cache-Control'] = 'no-store'
    return response


def local_db(filename: str, env: str = "") -> Callable[[], str]:
    def resolve() -> str:
        if env and os.getenv(env):
            return os.environ[env]
        relative = Path('data') / ('funds.sqlite' if filename == 'funds.sqlite' else f'sqlite/{filename}')
        local = ROOT / relative
        return str(local if local.exists() else Path('/var/www/valuation') / relative)
    return resolve


@dataclass(frozen=True)
class Dataset:
    vi: str
    en: str
    path: Callable[[], str]
    table: str
    columns: str
    date_column: str = ""
    symbol_column: str = ""
    require_symbols: bool = False
    note_vi: str = "Ô trống là dữ liệu chưa có."
    note_en: str = "A blank cell means no data."

    @property
    def fields(self) -> list[str]:
        return self.columns.split(',')


DATASETS = {
    'index-valuations': Dataset(
        'P/E, P/B và giá VNINDEX',
        'VNINDEX valuations and prices',
        partial(db_file, "valuation"),
        'valuation_history',
        'date,pe,pb,vnindex,open,high,low,close,volume,ema50',
        'date',
    ),
    'index-prices': Dataset(
        'Lịch sử chỉ số thị trường',
        'Market index history',
        partial(db_file, "index_history"),
        'market_index_history',
        'symbol,tradingDate,openIndex,highestIndex,lowestIndex,closeIndex,totalVolume,totalValue,indexChange,percentIndexChange',
        'tradingDate',
        'symbol',
    ),
    'stock-prices': Dataset(
        'Giá cổ phiếu (chưa điều chỉnh)',
        'Stock prices (unadjusted)',
        partial(db_file, "prices"),
        'stock_price_history',
        'symbol,time,open,high,low,close,volume',
        'time',
        'symbol',
        True,
        note_vi='Giá khớp lệnh gốc, chưa tính chia tách và cổ tức nên có thể khác biểu đồ. Ô trống là chưa có dữ liệu.',
        note_en='Prices as traded, before splits and dividends, so they may differ from the chart. A blank cell means no data.',
    ),
    'adjusted-prices': Dataset(
        'Giá cổ phiếu (đã điều chỉnh)',
        'Stock prices (adjusted)',
        partial(db_file, "adjusted_prices"),
        'stock_price_history',
        'symbol,time,open,high,low,close,volume',
        'time',
        'symbol',
        True,
        note_vi='Giá đã điều chỉnh theo chia tách và cổ tức, giống biểu đồ. Cập nhật mỗi sáng thứ Bảy. Giá cũ thay đổi sau mỗi lần điều chỉnh mới, nên hãy tải lại cả chuỗi thay vì ghép với tệp cũ.',
        note_en='Adjusted for splits and dividends, as on the chart. Updated every Saturday morning. Past prices change after each new adjustment, so download the whole series again instead of joining it to an older file.',
    ),
    'daily-ratios': Dataset(
        'P/E, P/B cổ phiếu theo ngày',
        'Daily stock PE and PB',
        partial(db_file, "ratio_daily"),
        'ratio_daily_history',
        'ticker,trading_date,pe,pb',
        'trading_date',
        'ticker',
    ),
    'companies': Dataset(
        'Danh mục doanh nghiệp và ngành',
        'Company and sector directory',
        partial(db_file, "company"),
        'companies',
        'ticker,organ_name,en_organ_name,floor,icb_code1,icb_name1,icb_code2,icb_name2,icb_code3,icb_name3,icb_code4,icb_name4',
        symbol_column='ticker',
    ),
    'hose-boards': Dataset(
        'Phân bảng HOSE (PRIME / STANDARD)',
        'HOSE boards (PRIME / STANDARD)',
        partial(db_file, "company"),
        'hose_board_list',
        'ticker,board,organ_name,en_organ_name,icb_name3',
        symbol_column='ticker',
        note_vi='Mọi cổ phiếu niêm yết trên HOSE; lọc cột board = PRIME để lấy Bảng Chính.',
        note_en='Every share listed on HOSE; filter board = PRIME for the Prime Board.',
    ),
    'screener': Dataset(
        'Bộ lọc cổ phiếu — bản mới nhất',
        'Latest stock screener snapshot',
        partial(db_file, "screening"),
        'screening_data',
        'ticker,exchange,marketPrice,marketCap,accumulatedVolume,accumulatedValue,dailyPriceChangePercent,ttmPe,ttmPb,ttmRoe,netMargin,grossMargin,revenueGrowthYoy,npatmiGrowthYoyQm1,viSector,enSector',
        symbol_column='ticker',
    ),
    'foreign-flow': Dataset(
        'Giao dịch khối ngoại theo phút',
        'Foreign trading by minute',
        local_db('vci_foreign.sqlite', 'VCI_FOREIGN_DB_PATH'),
        'foreign_volume_minute',
        'trading_date,minute,buy_volume,sell_volume,buy_value,sell_value',
        'trading_date',
    ),
    'macro-prices': Dataset(
        'Vĩ mô Việt Nam và giá quốc tế',
        'Vietnam macro and world prices',
        local_db('macro_history.sqlite'),
        'macro_series',
        'symbol,date,value',
        'date',
        'symbol',
        note_vi='Mỗi chỉ tiêu có một mã và một đơn vị. Chữ cuối của mã là tần suất: D ngày, M tháng, Q quý, Y năm. Số theo tháng, quý, năm ghi vào ngày cuối kỳ. Chỉ số giá (CPI, PPI) có lúc đổi năm gốc.',
        note_en='Each indicator has one code and one unit. The last letter of the code is the frequency: D daily, M monthly, Q quarterly, Y yearly. Monthly, quarterly and yearly values are dated at the end of the period. Price indexes (CPI, PPI) are rebased at times.',
    ),
    'news-events': Dataset(
        'Tin tức và sự kiện doanh nghiệp',
        'Company news and events',
        partial(db_file, "news_events"),
        'items',
        'symbol,tab,public_date,title',
        'public_date',
        'symbol',
    ),
    'fund-nav': Dataset(
        'Lịch sử NAV quỹ',
        'Fund NAV history',
        local_db('funds.sqlite', 'FUNDS_DB_PATH'),
        'fund_nav',
        'symbol,date,nav',
        'date',
        'symbol',
    ),
    'market-breadth': Dataset(
        'Độ rộng thị trường trên EMA50',
        'Market breadth above EMA50',
        partial(db_file, "valuation"),
        'ema_breadth_history',
        'trading_date,above_count,total_count,above_percent',
        'trading_date',
    ),
}


# The row shown as an example of each column; other datasets show their latest row.
EXAMPLE_SYMBOLS = {
    'index-prices': 'VNINDEX', 'macro-prices': 'VN_CPI_YOY_M', 'fund-nav': 'DCDS',
}
# Codes people cannot be expected to know, so the page lists them.
LISTED_SYMBOLS = {
    'index-prices': "SELECT DISTINCT symbol, '' FROM market_index_history",
    'macro-prices': "SELECT DISTINCT symbol, '' FROM macro_series",
    'fund-nav': "SELECT symbol, coalesce(json_extract(metadata, '$.name'), '') FROM funds"
                " WHERE symbol IN (SELECT symbol FROM fund_nav)",
}
# Datasets whose own note matters to someone reading the file.
EXPLAINED = {'macro-prices', 'adjusted-prices', 'stock-prices', 'hose-boards'}
# Still served for old links, but no longer offered: the board is a column of 'companies'.
MERGED = {'hose-boards'}
CATALOG_SECONDS = 600
# The shares still on HNX at its last session, 2026-12-23; all of them moved to HOSE on 2026-12-28.
HNX_LAST = frozenset((ROOT / 'config/hnx_last.txt').read_text(encoding='utf-8').split())
_catalog: tuple[float, list[dict]] = (0.0, [])


def standard_columns(ds: Dataset) -> dict[str, str]:
    columns = projection(ds.table, ds.fields)
    # The exchange column already says this in a cleaner form.
    columns.pop('source_listing_code', None)
    if ds.table == 'companies':
        listed = ', '.join(f"'{symbol}'" for symbol in sorted(HNX_LAST))
        added = {
            'board': '(SELECT b.board FROM hose_boards b WHERE b.ticker = companies.ticker)',
            'former_exchange': f"CASE WHEN {columns['symbol']} IN ({listed}) THEN 'HNX' END",
        }
        place = list(columns).index('exchange') + 1
        columns = dict([*list(columns.items())[:place], *added.items(), *list(columns.items())[place:]])
    # The source writes 0 where a ratio is missing or earnings are negative.
    for name in {'pe', 'pb', 'pe_ttm', 'pb_ttm'} & set(columns):
        columns[name] = f'NULLIF({columns[name]}, 0)'
    if ds.table == 'valuation_history':
        # Both hold the same index level.
        columns['close_points'] = f"coalesce({columns['close_points']}, {columns.pop('vnindex_points')})"
    if ds.table == 'macro_series':
        columns['unit'] = 'symbol'  # replaced with the unit of the series, see with_units
    return columns


def column_labels(ds: Dataset, fields) -> dict[str, tuple[str, str]]:
    """{field: (Vietnamese, English)}; macro symbols are not ticker codes."""
    labels = {field: LABELS[field] for field in fields}
    if ds.table == 'macro_series':
        labels['symbol'] = ('Mã chỉ tiêu', 'Series code')
    return labels


def with_units(fields: list[str], rows, lang: str) -> list[tuple]:
    """Macro rows with the unit of their series in the ``unit`` column."""
    place = fields.index('unit')
    units = {symbol: series.unit[lang == 'en'] for symbol, series in MACRO_SERIES.items()}
    return [(*row[:place], units.get(row[place], ''), *row[place + 1:]) for row in map(tuple, rows)]


def wide_table(rows) -> tuple[list[str], list[list], dict[str, str]]:
    """(columns, rows, labels) with one row a date and one column a macro series."""
    symbols = sorted({symbol for symbol, _, _ in rows}, key=list(MACRO_SERIES).index)
    place = {symbol: index for index, symbol in enumerate(symbols, 1)}
    table: dict[str, list] = {}
    for symbol, day, value in rows:
        table.setdefault(day, [day] + [None] * len(symbols))[place[symbol]] = value
    labels = {'date': localized(*LABELS['date'])}
    for symbol in symbols:
        series = MACRO_SERIES[symbol]
        name, unit = localized(series.vi, series.en), f' ({localized(*series.unit)})'
        # Stata allows 80 characters, and the unit must survive.
        labels[symbol] = (name if len(name + unit) <= 80 else name[:79 - len(unit)].rstrip() + '…') + unit
    return ['date', *symbols], [table[day] for day in sorted(table)], labels


def _details(key: str, ds: Dataset) -> dict:
    """What a dataset holds right now: coverage, size, one example row and its symbols."""
    result = {'available': False, 'first_date': None, 'last_date': None, 'rows': None, 'rows_last_year': None, 'examples': {}, 'options': []}
    try:
        with read_connection(ds.path(), timeout=1) as conn:
            where, params = '', []
            if ds.symbol_column:
                where, params = f' WHERE {ds.symbol_column} = ?', [EXAMPLE_SYMBOLS.get(key, 'FPT')]
            order = f' ORDER BY {ds.date_column} DESC' if ds.date_column else ''
            standard = standard_columns(ds)
            layouts = (('raw', ds.columns, ds.fields), ('standard', select_columns(standard), list(standard)))
            for layout, columns, names in layouts:
                query = f'SELECT {columns} FROM {ds.table}'
                row = (conn.execute(f'{query}{where}{order} LIMIT 1', params).fetchone()
                       or conn.execute(f'{query} LIMIT 1').fetchone())
                if row is None:
                    return result
                example = with_units(names, [row], 'en')[0] if 'unit' in names else tuple(row)
                result['examples'][layout] = dict(zip(names, example))
            if ds.date_column:
                # Two queries, so each can use the index.
                for name, function in (('first_date', 'min'), ('last_date', 'max')):
                    value = conn.execute(f'SELECT {function}({ds.date_column}) FROM {ds.table}').fetchone()[0]
                    result[name] = str(value)[:10]
            if not ds.require_symbols:
                result['rows'] = conn.execute(f'SELECT count(*) FROM {ds.table}').fetchone()[0]
                if ds.date_column:
                    start = date.fromisoformat(result['last_date']) - timedelta(days=365)
                    result['rows_last_year'] = conn.execute(
                        f'SELECT count(*) FROM {ds.table} WHERE {ds.date_column} > ?', [start.isoformat()]).fetchone()[0]
            if key in LISTED_SYMBOLS:
                result['options'] = [
                    {'symbol': symbol, 'name': {'vi': name, 'en': name}}
                    for symbol, name in conn.execute(LISTED_SYMBOLS[key])
                ]
                if key == 'macro-prices':  # Vietnam first, as listed in MACRO_SERIES
                    order = {symbol: place for place, symbol in enumerate(MACRO_SERIES)}
                    for option in result['options']:
                        series = MACRO_SERIES.get(option['symbol'])
                        if series:
                            option |= {'group': series.group, 'name': {'vi': series.vi, 'en': series.en}}
                    result['options'].sort(key=lambda option: order.get(option['symbol'], len(order)))
            result['available'] = True
    except (sqlite3.Error, OSError):
        logger.warning('Market dataset unavailable: %s', key)
    return result


def _datasets() -> list[dict]:
    global _catalog
    built, datasets = _catalog
    if datasets and time.monotonic() - built < CATALOG_SECONDS:
        return datasets
    datasets = []
    for key, ds in DATASETS.items():
        if key in MERGED:
            continue
        standard = list(standard_columns(ds))
        datasets.append({
            'id': key, 'name': {'vi': ds.vi, 'en': ds.en}, **_details(key, ds),
            'standard_columns': standard, 'columns': ds.fields,
            'labels': {field: dict(zip(('vi', 'en'), pair)) for field, pair in column_labels(ds, (*ds.fields, *standard)).items()},
            'dated': bool(ds.date_column), 'symbols': bool(ds.symbol_column), 'require_symbols': ds.require_symbols,
            'note': {'vi': ds.note_vi, 'en': ds.note_en},
        })
    # A database being replaced should not hide its dataset for ten minutes.
    if all(item['available'] for item in datasets):
        _catalog = (time.monotonic(), datasets)
    return datasets


@market_exports_bp.get('/catalog')
def catalog():
    return jsonify({'max_rows': MAX_ROWS, 'datasets': _datasets()})


def export_columns(dataset: Dataset, args) -> dict[str, str]:
    """{column in the file: SQL expression}, limited to ``columns`` when given."""
    layout = args.get('layout', 'raw')
    if layout not in ('raw', 'standard'):
        raise ValueError('Unknown export layout')
    columns = standard_columns(dataset) if layout == 'standard' else {name: name for name in dataset.fields}
    wanted = {name for name in args.get('columns', '').split(',') if name}
    if wanted - set(columns):
        raise ValueError('Unknown column')
    return {name: sql for name, sql in columns.items() if not wanted or name in wanted}


def export_query(dataset: Dataset, args, unlimited: bool = False) -> tuple[str, list]:
    """Only identifiers from the fixed dataset registry can enter SQL. ``unlimited`` is for the owner's page."""
    where, params = [], []
    dates = []
    for key, operator in [('from', '>='), ('to', '<')]:
        raw = args.get(key, '')
        if not raw:
            dates.append(None)
            continue
        if not dataset.date_column:
            raise ValueError('This dataset is a latest snapshot; date filters are unsupported.')
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', raw):
            raise ValueError('Dates must use YYYY-MM-DD.')
        parsed = date.fromisoformat(raw)
        dates.append(parsed)
        # ISO timestamps also match the complete inclusive final day.
        if key == 'to':
            raw = (parsed + timedelta(days=1)).isoformat()
        where.append(f'{dataset.date_column} {operator} ?')
        params.append(raw)
    if all(dates) and dates[0] > dates[1]:
        raise ValueError('The start date must not exceed the end date.')
    symbols = [symbol.strip().upper() for symbol in args.get('symbols', '').split(',') if symbol.strip()]
    if dataset.require_symbols and not symbols and not unlimited:
        raise ValueError('Select at least one symbol (up to 50).')
    if symbols:
        if not dataset.symbol_column:
            raise ValueError('Symbol filters are unsupported for this dataset.')
        if (len(symbols) > 50 and not unlimited) or any(not re.fullmatch(r'[A-Z0-9^][A-Z0-9.^=:_-]{0,39}', symbol) for symbol in symbols):
            raise ValueError('Invalid symbols; select up to 50 symbols.')
        if dataset.table == 'macro_series':
            symbols = list(dict.fromkeys(MACRO_ALIASES.get(code, code) for code in symbols))
        # NOCASE permits provider-specific index spelling (e.g. HNXIndex).
        where.append(f'{dataset.symbol_column} COLLATE NOCASE IN ({",".join("?" for _ in symbols)})')
        params.extend(symbols)
    # With the table's name these are the stored columns, whose index already has this order.
    order = ','.join(f'{dataset.table}.{column}' for column in (dataset.symbol_column, dataset.date_column) if column)
    sql = f'SELECT {select_columns(export_columns(dataset, args))} FROM {dataset.table}'
    if where:
        sql += ' WHERE ' + ' AND '.join(where)
    if order:
        sql += ' ORDER BY ' + order
    return (sql, params) if unlimited else (sql + ' LIMIT ?', params + [MAX_ROWS + 1])


def excel_range_ok(dataset: Dataset, args) -> bool:
    """Excel takes far more CPU than CSV, so history is exported one year at a time.

    Macro tables hold a period a column, which is light: 100,000 values take about two seconds.
    """
    if not dataset.date_column or dataset.table == 'macro_series':
        return True
    if not args.get('from') or not args.get('to'):
        return False
    return (date.fromisoformat(args['to']) - date.fromisoformat(args['from'])).days < MAX_EXCEL_DAYS


def safe_cell(value):
    # Spreadsheet formula injection protection applies to text, not negative numbers.
    if isinstance(value, str) and value.lstrip().startswith(('=', '+', '-', '@', '\t', '\r', '\n')):
        return "'" + value
    return value


@market_exports_bp.get('/market')
@rate_limit_download
def export_market_route():
    # A few symbols as CSV take milliseconds; larger files are built outside the web worker.
    symbols = [item for item in request.args.get('symbols', '').split(',') if item.strip()]
    if 0 < len(symbols) <= 3 and request.args.get('format', 'csv') == 'csv':
        return export_market()
    return deliver_export('market')


def series_names(dataset_id: str, dataset: Dataset) -> dict[str, tuple[str, str]] | None:
    """Name and unit of symbols that mean little by themselves."""
    if dataset_id == 'macro-prices':
        return {symbol: (localized(vi, en), localized(*unit)) for symbol, (*_, vi, en, unit) in MACRO_SERIES.items()}
    if dataset_id == 'fund-nav':
        with read_connection(dataset.path()) as conn:
            return {symbol: (name, '') for symbol, name in conn.execute(LISTED_SYMBOLS[dataset_id])}
    return None


def macro_rows(dataset: Dataset, args, unlimited: bool = False) -> tuple[list, list]:
    """Every column in the chosen period, and the 13 months before it for comparing with last year."""
    chosen = {key: args[key] for key in ('from', 'to', 'symbols') if args.get(key)} | {'layout': 'raw'}
    parts = [chosen]
    if 'from' in chosen:
        start = date.fromisoformat(chosen['from'])
        parts.append(chosen | {'from': (start - timedelta(days=400)).isoformat(), 'to': (start - timedelta(days=1)).isoformat()})
    with read_connection(dataset.path()) as conn:
        table, *history = [[tuple(row) for row in conn.execute(*export_query(dataset, part, unlimited))] for part in parts]
    return table, history[0] if history else []


def export_market():
    dataset_id = request.args.get('dataset', '')
    dataset = DATASETS.get(dataset_id)
    if dataset is None:
        return jsonify({'error': 'Unknown dataset.'}), 400
    if language() not in ('vi', 'en'):
        return jsonify({'error': 'label_lang must be vi or en.'}), 400
    fmt = request.args.get('format', 'csv')
    if fmt not in {'csv', 'xlsx', 'dta'}:
        return jsonify({'error': 'Format must be csv, xlsx or dta.'}), 400
    wide = request.args.get('shape') == 'wide' and fmt != 'xlsx'
    if wide and dataset_id != 'macro-prices':
        return jsonify({'error': 'Only macro data has a wide shape.'}), 400
    args = {key: value for key, value in request.args.items() if key != 'columns'} if wide else request.args
    try:
        sql, params = export_query(dataset, args)
    except (ValueError, OverflowError):
        return jsonify({'error': 'Invalid filters. Use YYYY-MM-DD, an ordered date range and up to 50 valid symbols; stock prices require symbols.'}), 400
    if fmt == 'xlsx' and not excel_range_ok(dataset, request.args):
        return jsonify({'error': 'Excel is limited to one year per file: set from and to. Use CSV or Stata for more.'}), 413
    try:
        with read_connection(dataset.path()) as conn:
            rows = conn.execute(sql, params).fetchall()
    except (sqlite3.Error, OSError):
        logger.exception('Market export unavailable: %s', dataset_id)
        return jsonify({'error': 'This dataset is temporarily unavailable.'}), 503
    if not rows:
        return jsonify({'error': 'No data matches these filters.'}), 404
    if len(rows) > MAX_ROWS:
        return jsonify({'error': f'The selection exceeds {MAX_ROWS:,} rows. Narrow the date range or symbols; no data was truncated.'}), 413
    standard = request.args.get('layout') == 'standard'
    fields = list(export_columns(dataset, args))
    symbols = [item.strip().upper() for item in request.args.get('symbols', '').split(',') if item.strip()]
    labels = {field: localized(*pair) for field, pair in column_labels(dataset, fields).items()}
    if wide:
        fields, rows, labels = wide_table([tuple(row)[:3] for row in rows])
    elif 'unit' in fields:
        # Units are English unless Vietnamese headers were asked for.
        rows = with_units(fields, rows, 'vi' if request.args.get('label_lang') == 'vi' else 'en')
    output = io.BytesIO()
    if fmt == 'dta':
        write_stata(output, fields, rows, labels=labels)
        mimetype = 'application/octet-stream'
    elif fmt == 'csv':
        text = io.StringIO(newline='')
        writer = csv.writer(text)
        writer.writerow([f'{labels[f]} [{f}]' for f in fields] if 'label_lang' in request.args else fields)
        # Six decimals drop floating-point noise such as 1701.950494448491.
        writer.writerows(tuple(round(v, 6) if standard and isinstance(v, float) else safe_cell(v) for v in row) for row in rows)
        output.write(text.getvalue().encode('utf-8-sig'))
        mimetype = 'text/csv'
    elif dataset_id == 'macro-prices':
        # Laid out by indicator and period, so the choice of columns does not apply.
        table, history = macro_rows(dataset, request.args)
        write_macro_workbook(output, title=localized(dataset.vi, dataset.en), rows=table, history=history)
        mimetype = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    else:
        write_market_workbook(
            output, title=localized(dataset.vi, dataset.en),
            note=localized(dataset.note_vi, dataset.note_en) if dataset_id in EXPLAINED else localized(
                'Ô trống là chưa có dữ liệu.', 'A blank cell means no data.'),
            fields=fields, labels=labels, rows=rows, symbols=symbols, series=series_names(dataset_id, dataset),
        )
        mimetype = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    output.seek(0)
    response = send_file(output, mimetype=mimetype, as_attachment=True,
                         download_name=f"{file_stem(dataset_id, dataset, request.args)}.{fmt}")
    response.headers['Cache-Control'] = 'no-store'
    response.headers['X-Export-Rows'] = str(len(rows))
    return response


# Short names for the files; the other datasets use their id.
FILE_NAMES = {
    'index-valuations': 'valuations', 'index-prices': 'indices', 'stock-prices': 'prices', 'adjusted-prices': 'adjusted',
    'daily-ratios': 'ratios', 'hose-boards': 'hose', 'foreign-flow': 'foreign', 'macro-prices': 'macro',
    'news-events': 'news', 'fund-nav': 'funds', 'market-breadth': 'breadth',
}


def file_stem(dataset_id: str, dataset: Dataset, args) -> str:
    """``prices_FPT-VCB_2024-2026``: what is inside, without the extension."""
    symbols = [item.strip() for item in args.get('symbols', '').split(',') if item.strip()]
    when = period(args.get('from', ''), args.get('to', '')) if dataset.date_column else date.today().isoformat()
    return file_name(FILE_NAMES.get(dataset_id, dataset_id), symbols, when)
