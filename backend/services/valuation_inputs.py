"""Load valuation inputs and industry peers from the local SQLite databases."""

import logging
import sqlite3
import threading
import time
from datetime import date
from backend.db import db_file
from backend.services.financials import (
    has_vci_financial_db,
    load_eps_history_yearly as vci_load_eps_history,
    load_ttm_eps as vci_load_ttm_eps,
    load_ttm_financial_components as vci_load_ttm_financial_components,
    load_latest_balance_sheet_components as vci_load_balance_sheet_components,
    load_normalized_roe,
    load_parent_equity,
    load_prior_year_components,
    load_eps_cagr as vci_load_eps_cagr,
)
from backend.services.valuation_math import _to_float

logger = logging.getLogger(__name__)





class IndustryCacheEntry:
    __slots__ = ('created_at', 'rows')

    def __init__(self, created_at: float, rows: list[tuple[str, float, float, float]]):
        self.created_at = created_at
        self.rows = rows




def load_stats_row(symbol: str) -> dict | None:
    """Load TTM ratios for a single symbol from vci_stats_financial.sqlite.

    Returns dict with keys: pe, pb, ps, roe, shares, market_cap — or None if not found.
    """
    sf_path = db_file("stats_financial")
    conn = sqlite3.connect(sf_path)
    conn.row_factory = sqlite3.Row
    try:
        row = conn.execute(
            "SELECT pe, pb, ps, roe, shares, market_cap FROM stats_financial WHERE UPPER(ticker) = ?",
            (symbol.upper(),),
        ).fetchone()
        return dict(row) if row else None
    except Exception:
        return None
    finally:
        conn.close()




def load_overview(symbol: str, sf_row: dict | None) -> dict | None:
    """Build an overview-compatible row from VCI company + screening DBs.

    Used as fallback when stocks_optimized.db overview table is empty or missing.
    Returns a dict with keys: symbol, industry, current_price, eps_ttm, bvps, pe, pb.
    """
    symbol = symbol.upper()

    industry = 'Unknown'
    current_price = None
    pe = 0.0
    pb = 0.0
    is_bank = False

    target_price = None

    # Industry + isbank + target_price from vci_company
    try:
        conn = sqlite3.connect(db_file("company"))
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT icb_name4, icb_name3, icb_name2, isbank, target_price FROM companies WHERE UPPER(ticker) = ?",
            (symbol,),
        ).fetchone()
        if row:
            industry = row['icb_name4'] or row['icb_name3'] or row['icb_name2'] or 'Unknown'
            is_bank = bool(row['isbank'])
            target_price = float(row['target_price']) if row['target_price'] else None
        conn.close()
    except Exception as exc:
        logger.debug(f"VCI company lookup failed for {symbol}: {exc}")

    if industry == 'Unknown':
        # Try sector name from screening as secondary fallback
        try:
            conn = sqlite3.connect(db_file("screening"))
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                "SELECT viSector, enSector FROM screening_data WHERE UPPER(ticker) = ?",
                (symbol,),
            ).fetchone()
            if row:
                industry = row['viSector'] or row['enSector'] or 'Unknown'
            conn.close()
        except Exception:
            pass

    # Current price + PE/PB from stats_financial (TTM)
    if sf_row:
        pe = _to_float(sf_row.get('pe'))
        pb = _to_float(sf_row.get('pb'))

    # Market price from screening (live, updated every few minutes)
    try:
        conn = sqlite3.connect(db_file("screening"))
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT marketPrice FROM screening_data WHERE UPPER(ticker) = ?",
            (symbol,),
        ).fetchone()
        if row and row['marketPrice']:
            current_price = float(row['marketPrice'])
        conn.close()
    except Exception:
        pass

    if industry == 'Unknown' and pe == 0.0 and current_price is None:
        # Symbol truly not found in any VCI source
        return None

    return {
        'symbol': symbol,
        'industry': industry,
        'current_price': current_price,
        'eps_ttm': 0.0,
        'bvps': 0.0,
        'pe': pe,
        'pb': pb,
        'is_bank': is_bank,
        'target_price': target_price,
    }




class PeerCache:
    """Cache of (symbol, pe, pb, market_cap) tuples for an ICB industry group.

    Peers are identified via vci_screening.icbCodeLv2 and their PE/PB come
    from vci_stats_financial.stats_financial (updated daily, ~1500 stocks).
    The old approach read ttmPe/ttmPb from vci_screening directly, but those
    columns were never populated because the sync step failed due to a SQLite
    lock race between cron jobs.
    """

    def __init__(self, ttl_seconds: int = 3600):
        self._ttl_seconds = ttl_seconds
        self._lock = threading.Lock()
        self._cache: dict[str, IndustryCacheEntry] = {}

    def get_rows(self, screening_db_path: str, icb_code_lv2: str) -> list[tuple[str, float, float, float]]:
        icb_code_lv2 = str(icb_code_lv2)
        now = time.time()
        entry = self._cache.get(icb_code_lv2)
        if entry and (now - entry.created_at) < self._ttl_seconds:
            return entry.rows

        with self._lock:
            entry = self._cache.get(icb_code_lv2)
            if entry and (now - entry.created_at) < self._ttl_seconds:
                return entry.rows

            sf_path = db_file("stats_financial")
            rows: list[tuple[str, float, float, float]] = []
            conn = sqlite3.connect(screening_db_path)
            conn.row_factory = sqlite3.Row
            try:
                conn.execute("ATTACH DATABASE ? AS sf", (sf_path,))
                cur = conn.execute(
                    """
                    SELECT s.ticker, sf.pe, sf.pb, s.marketCap
                    FROM screening_data s
                    JOIN sf.stats_financial sf ON sf.ticker = s.ticker COLLATE NOCASE
                    WHERE s.icbCodeLv2 = ?
                      AND (sf.pe IS NOT NULL OR sf.pb IS NOT NULL)
                    """,
                    (icb_code_lv2,),
                )
                for row in cur:
                    rows.append((
                        str(row['ticker']).upper(),
                        _to_float(row['pe']),
                        _to_float(row['pb']),
                        _to_float(row['marketCap']),
                    ))
            except Exception:
                rows = []
            finally:
                try:
                    conn.execute("DETACH DATABASE sf")
                except Exception:
                    pass
                conn.close()

            self._cache[icb_code_lv2] = IndustryCacheEntry(now, rows)
            return rows




peer_cache = PeerCache(ttl_seconds=3600)




def next_twelve_months(years: list[dict], today: date) -> dict | None:
    """Blend this year's and next year's forecast by the time left in the year.

    In December this year's EPS is almost fully earned, so using it alone
    would value the company on trailing profit.
    """
    forecasts = {int(row['year']): row for row in years if row['is_forecast'] and row.get('eps')}
    current, following = forecasts.get(today.year), forecasts.get(today.year + 1)
    if not current or not following:
        return current or following
    elapsed = today.timetuple().tm_yday / 366.0
    def blend(field):
        a, b = current.get(field), following.get(field)
        return b if a is None else a if b is None else (1.0 - elapsed) * a + elapsed * b
    return {**following, **{field: blend(field) for field in ('eps', 'roe', 'profit_growth', 'revenue_growth')},
            'blend': {str(today.year): round(1.0 - elapsed, 4), str(today.year + 1): round(elapsed, 4)}}


def load_forecast(symbol: str) -> dict:
    """Load the next-twelve-month VCI analyst forecast from the valuation cache.

    Forecast P/E and P/B are implied market multiples at publication, so they
    are retained as an audit check rather than used as a target multiple. EPS
    and ROE are the analyst forecast inputs that can drive fair value.
    """
    symbol = str(symbol or '').upper().strip()
    empty = {'selected': None, 'years': [], 'fetched_at': None, 'source': 'missing'}
    if not symbol:
        return empty
    try:
        conn = sqlite3.connect(f"file:{db_file("valuation_cache")}?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """SELECT year, is_forecast, revenue_growth, profit_growth, pe, pb,
                      roe, eps, dividend_yield, fetched_at
               FROM vci_financial_data_years
               WHERE UPPER(ticker) = ? ORDER BY year ASC""",
            (symbol,),
        ).fetchall()
        conn.close()
    except (sqlite3.Error, OSError):
        return empty

    years = []
    for row in rows:
        record = dict(row)
        record['is_forecast'] = bool(record.get('is_forecast'))
        years.append(record)
    selected = next_twelve_months(years, date.today())
    return {
        'selected': selected,
        'years': years,
        'fetched_at': (selected or {}).get('fetched_at'),
        'source': 'sqlite.valuation_cache.vci_financial_data_years' if years else 'missing',
    }





def load_eps_history(symbol: str, limit: int = 10) -> list[dict]:
    """EPS history from VCI annual income statements."""
    symbol = symbol.upper()
    if has_vci_financial_db():
        try:
            result = vci_load_eps_history(symbol, limit=limit)
            if result:
                return result
        except Exception as exc:
            logger.debug(f"VCI EPS history failed for {symbol}: {exc}")
    return []




def load_peer_details(screening_db_path: str, icb_code_lv2: str, symbol: str) -> list[dict]:
    """Load peer details for stocks in the same ICB industry group.

    PE/PB/ROE come from vci_stats_financial.sqlite (updated daily).
    Market cap and sector labels come from vci_screening.sqlite.
    """
    symbol = symbol.upper()
    icb_code_lv2 = str(icb_code_lv2)

    sf_path = db_file("stats_financial")
    conn = sqlite3.connect(screening_db_path)
    conn.row_factory = sqlite3.Row
    peers: list[dict] = []
    try:
        conn.execute("ATTACH DATABASE ? AS sf", (sf_path,))
        rows = conn.execute(
            """
            SELECT s.ticker, s.marketCap, s.viSector, s.enSector,
                   sf.pe, sf.pb, sf.ps, sf.roe, sf.roa
            FROM screening_data s
            LEFT JOIN sf.stats_financial sf ON sf.ticker = s.ticker COLLATE NOCASE
            WHERE s.icbCodeLv2 = ?
              AND UPPER(s.ticker) != ?
            ORDER BY
              CASE WHEN s.marketCap IS NULL THEN 1 ELSE 0 END,
              s.marketCap DESC,
              s.ticker ASC
            """,
            (icb_code_lv2, symbol),
        )
        for row in rows:
            sym = str(row['ticker']).upper()
            roe_raw = _to_float(row['roe'])
            roa_raw = _to_float(row['roa'])
            peers.append({
                'symbol': sym,
                'pe': _to_float(row['pe']),
                'pb': _to_float(row['pb']),
                'ps': _to_float(row['ps']),
                'roe': roe_raw * 100.0 if 0 < abs(roe_raw) <= 1 else roe_raw,
                'roa': roa_raw * 100.0 if 0 < abs(roa_raw) <= 1 else roa_raw,
                'market_cap': _to_float(row['marketCap']),
                'sector': (row['viSector'] or row['enSector'] or ''),
            })
    except Exception:
        peers = []
    finally:
        try:
            conn.execute("DETACH DATABASE sf")
        except Exception:
            pass
        conn.close()
    return peers





def merge_peer_details(screening_peers: list[dict], overview_peers: list[dict]) -> list[dict]:
    merged: dict[str, dict] = {}

    for peer in overview_peers:
        sym = str(peer.get('symbol') or '').upper()
        if not sym:
            continue
        merged[sym] = {
            'symbol': sym,
            'pe': _to_float(peer.get('pe')),
            'pb': _to_float(peer.get('pb')),
            'ps': 0.0,
            'roe': _to_float(peer.get('roe')),
            'roa': _to_float(peer.get('roa')),
            'market_cap': _to_float(peer.get('market_cap')),
            'sector': peer.get('sector') or '',
        }

    for peer in screening_peers:
        sym = str(peer.get('symbol') or '').upper()
        if not sym:
            continue
        base = merged.get(sym, {
            'symbol': sym,
            'pe': 0.0,
            'pb': 0.0,
            'ps': 0.0,
            'roe': 0.0,
            'roa': 0.0,
            'market_cap': 0.0,
            'sector': peer.get('sector') or '',
        })

        pe = _to_float(peer.get('pe'))
        pb = _to_float(peer.get('pb'))
        roe = _to_float(peer.get('roe'))
        mcap = _to_float(peer.get('market_cap'))

        if pe > 0:
            base['pe'] = pe
        if pb > 0:
            base['pb'] = pb
        if roe != 0:
            base['roe'] = roe
        if mcap > 0:
            base['market_cap'] = mcap
        if peer.get('sector'):
            base['sector'] = peer.get('sector')

        merged[sym] = base

    return sorted(
        merged.values(),
        key=lambda x: (
            0 if _to_float(x.get('market_cap')) > 0 else 1,
            -_to_float(x.get('market_cap')),
            str(x.get('symbol') or ''),
        ),
    )




def load_inputs(symbol: str, current_price_override: float | None = None) -> dict:
    symbol = symbol.upper()

    sf_row = load_stats_row(symbol)
    overview = load_overview(symbol, sf_row)
    if not overview:
        return {'success': False, 'error': f'Symbol {symbol} not found in overview'}

    industry = (overview['industry'] or 'Unknown')

    screening_db_path = db_file("screening")
    screening_row = None
    try:
        screening_conn = sqlite3.connect(screening_db_path)
        screening_conn.row_factory = sqlite3.Row
        screening_row = screening_conn.execute(
            """
            SELECT ticker, icbCodeLv2, viSector, enSector, marketPrice
            FROM screening_data
            WHERE UPPER(ticker) = ?
            LIMIT 1
            """,
            (symbol,),
        ).fetchone()
        screening_conn.close()
    except Exception:
        screening_row = None

    # vci_stats_financial: freshest TTM ratios (pe, pb, ps, roe, shares)
    sf_pe = _to_float(sf_row['pe']) if sf_row else 0.0
    sf_pb = _to_float(sf_row['pb']) if sf_row else 0.0
    sf_roe = _to_float(sf_row['roe']) if sf_row else 0.0
    sf_shares = _to_float(sf_row['shares']) if sf_row else 0.0

    screening_market_price = _to_float(screening_row['marketPrice']) if screening_row else 0.0

    current_price = _to_float(current_price_override) if current_price_override and current_price_override > 0 else _to_float(overview['current_price'])
    current_price_source = 'request.currentPrice' if current_price_override and current_price_override > 0 else 'vci_screening.marketPrice'

    # Use VCI marketPrice as current_price fallback (updated every 5-15 min)
    if not (current_price and current_price > 0) and screening_market_price > 0:
        current_price = screening_market_price
        current_price_source = 'vci_screening.marketPrice'

    ov_eps_ttm = _to_float(overview['eps_ttm'])
    ov_bvps = _to_float(overview['bvps'])
    ov_pe = _to_float(overview['pe'])
    ov_pb = _to_float(overview['pb'])

    eps = 0.0
    bvps = 0.0
    eps_source = 'missing'
    bvps_source = 'missing'

    # EPS priority: TTM from vci_financials.isa23 → annual isa23 → price/pe (circular fallback)
    fs_ttm_eps = vci_load_ttm_eps(symbol) if has_vci_financial_db() else None
    sf_eps = (screening_market_price / sf_pe) if (screening_market_price > 0 and sf_pe > 0) else 0.0
    if fs_ttm_eps is not None:
        eps = fs_ttm_eps
        eps_source = 'vci_financials.isa23 (TTM)'
    elif sf_eps > 0:
        eps = sf_eps
        eps_source = 'vci_stats_financial: marketPrice / pe (derived)'
    elif ov_eps_ttm > 0:
        eps = ov_eps_ttm
        eps_source = 'sqlite.overview.eps_ttm'
    elif current_price > 0 and ov_pe > 0:
        eps = current_price / ov_pe
        eps_source = 'derived: current_price / overview.pe'

    # BVPS priority: vci_stats_financial (marketPrice/pb) → overview.bvps → fallback
    sf_bvps = (screening_market_price / sf_pb) if (screening_market_price > 0 and sf_pb > 0) else 0.0
    if sf_bvps > 0:
        bvps = sf_bvps
        bvps_source = 'vci_stats_financial: marketPrice / pb'
    elif ov_bvps > 0:
        bvps = ov_bvps
        bvps_source = 'sqlite.overview.bvps'
    elif current_price > 0 and ov_pb > 0:
        bvps = current_price / ov_pb
        bvps_source = 'derived: current_price / overview.pb'

    # Normalize sf_roe: VCI returns decimal (0.15 = 15%)
    if 0 < abs(sf_roe) <= 1:
        sf_roe = sf_roe * 100.0
    roe_source = 'vci_stats_financial.roe' if sf_roe != 0 else 'missing'

    screening_industry_key = None
    screening_industry_name = None
    if screening_row:
        try:
            screening_industry_key = str(screening_row['icbCodeLv2']) if screening_row['icbCodeLv2'] is not None else None
        except Exception:
            screening_industry_key = None
        screening_industry_name = screening_row['viSector'] or screening_row['enSector']

    # shares_outstanding from vci_stats_financial.shares
    outstanding_share = 0.0
    if sf_shares > 0:
        outstanding_share = sf_shares

    market_cap_raw = _to_float((sf_row or {}).get('market_cap'))
    # TTM financial components (4-quarter sum when available)
    financial_components = vci_load_ttm_financial_components(symbol)
    balance_sheet_components = vci_load_balance_sheet_components(symbol)
    net_income_ttm = float(financial_components.get('net_income') or 0.0)
    net_income_source = financial_components.get('source', 'missing')
    # If BCTC has no net income, fall back to EPS × shares
    if net_income_source == 'missing' and eps > 0 and outstanding_share > 0:
        net_income_ttm = float(eps * outstanding_share)
        net_income_source = 'derived: eps_ttm * shares_outstanding'
    # Quarterly basic EPS (isa23) is often blank-as-zero in VCI data and is
    # reported on each quarter's own share count, so the four-quarter sum can
    # be far off (ACB summed to 542 VND). Parent-company profit over the
    # current share count is consistent with price and market cap.
    if net_income_source.startswith('vci_fs') and net_income_ttm != 0 and outstanding_share > 0:
        eps_reported = eps
        eps = net_income_ttm / outstanding_share
        eps_source = f"{net_income_source}: parent net income / shares (isa23 sum was {eps_reported:,.0f})"
    # VCI's ratio snapshot has no P/B or ROE for some companies (48 with
    # positive equity had no P/B). Derive them from the statements, so the
    # P/B and ROE-based models are not dropped.
    parent_equity = load_parent_equity(symbol)
    if parent_equity and parent_equity > 0:
        if bvps <= 0 and outstanding_share > 0:
            bvps = parent_equity / outstanding_share
            bvps_source = 'vci_fs: parent equity (bsa78 - bsa210) / shares'
        if sf_roe == 0 and net_income_source.startswith('vci_fs') and net_income_ttm != 0:
            sf_roe = net_income_ttm / parent_equity * 100.0
            roe_source = 'vci_fs: trailing parent net income / parent equity'
    implied_price_rw = (market_cap_raw / outstanding_share) if outstanding_share > 0 else 0.0
    eps_history_yearly = load_eps_history(symbol, limit=10)
    eps_cagr_3y = vci_load_eps_cagr(symbol, years=3) if has_vci_financial_db() else {'cagr': None, 'n_years': 0}
    eps_cagr_5y = vci_load_eps_cagr(symbol, years=5) if has_vci_financial_db() else {'cagr': None, 'n_years': 0}
    analyst_forecast = load_forecast(symbol)

    return {
        'success': True,
        'symbol': symbol,
        'industry': industry,
        'industry_screening_key': screening_industry_key,
        'industry_screening_name': screening_industry_name,
        'is_bank': overview.get('is_bank', False),
        'current_price': float(current_price),
        'current_price_source': current_price_source,
        'target_price': overview.get('target_price'),
        'eps_ttm': float(eps),
        'eps_source': eps_source,
        'bvps': float(bvps),
        'bvps_source': bvps_source,
        'implied_price_rw': float(implied_price_rw),
        'market_cap': float(market_cap_raw),
        'shares_outstanding': float(outstanding_share),
        'net_income_ttm': float(net_income_ttm),
        'net_income_source': net_income_source,
        'cashflow_components': financial_components,
        'cashflow_history': load_prior_year_components(symbol, financial_components.get('period_year')),
        'balance_sheet_components': balance_sheet_components,
        'eps_history_yearly': eps_history_yearly,
        'eps_growth_3y': eps_cagr_3y,
        'eps_growth_suggestion': eps_cagr_5y,
        'analyst_forecast': analyst_forecast,
        'screening_roe': float(sf_roe),
        'roe_source': roe_source,
        'parent_equity': parent_equity,
        'normalized_roe': load_normalized_roe(symbol, net_income_ttm, parent_equity),
        'sf_pe': float(sf_pe),
        'sf_pb': float(sf_pb),
    }
