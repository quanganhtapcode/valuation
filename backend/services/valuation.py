import logging
from datetime import date
from statistics import median
from typing import Dict, Any

from backend.services.valuation_reference import matched_peers
from backend.db import db_file
from backend.services.beta import suggest_wacc as _suggest_wacc
from backend.services.valuation_validation import validate_valuation_request
from backend.services.valuation_policy import (
    NO_CASHFLOW_MODELS,
    GROWTH_POLICY,
    build_valuation_policy,
    sector_archetype,
    suggest_growth,
)
from backend.services.vci_news_sqlite import default_news_db_path, summarize_symbol_news_signal
from backend.services.valuation_math import (
    _build_quality_score,
    _compute_weighted_average,
    _dcf_per_share,
    _median,
    build_scenarios,
    justified_forward_pe,
    _summarize,
    _to_float,
)
from backend.services.valuation_inputs import load_inputs, load_peer_details, merge_peer_details, peer_cache



logger = logging.getLogger(__name__)

# Pseudo-count of full-cohort peers mixed into a size-band peer median.
PEER_SHRINK_WEIGHT = 5



class ValuationService:
    def calculate(self, symbol: str, request_data: dict) -> Dict[str, Any]:
        return calculate_valuation(symbol, request_data)

    def calculate_sensitivity(self, symbol: str, request_data: dict) -> Dict[str, Any]:
        return calculate_sensitivity(symbol, request_data)




def calculate_valuation(symbol: str, request_data: dict) -> dict:
    request_data = validate_valuation_request(request_data)
    include_lists = bool(request_data.get('includeComparableLists') or request_data.get('include_comparable_lists'))
    include_quality = bool(request_data.get('includeQuality', True))
    try:
        comparable_list_limit = int(request_data.get('comparableListLimit') or (500 if include_lists else 50))
    except Exception:
        comparable_list_limit = 500 if include_lists else 50
    comparable_list_limit = max(0, min(comparable_list_limit, 2000))

    current_price_override = _to_float(request_data.get('currentPrice'))
    inputs = load_inputs(
        symbol=symbol,
        current_price_override=current_price_override if current_price_override > 0 else None,
    )
    if not inputs.get('success'):
        return inputs

    industry = inputs['industry']
    current_price = float(inputs['current_price'])
    eps = float(inputs['eps_ttm'])
    bvps = float(inputs['bvps'])
    shares_outstanding = float(inputs.get('shares_outstanding') or 0.0)
    net_income_ttm = float(inputs.get('net_income_ttm') or 0.0)

    is_bank = bool(inputs.get('is_bank', False))
    analyst_forecast = inputs.get('analyst_forecast') or {}
    selected_forecast = analyst_forecast.get('selected') or {}
    # If coverage ends this year, retain its remaining months and use the
    # sector baseline for the uncovered months. Never call this full coverage.
    partial = selected_forecast.get('remaining_weight')
    if not selected_forecast.get('blend') and not partial:
        selected_forecast = {}
    forecast_eps = _to_float(selected_forecast.get('eps'))
    forecast_roe_pct = _to_float(selected_forecast.get('roe'))
    forecast_profit_growth_pct = _to_float(selected_forecast.get('profit_growth'), float('nan'))
    if partial:
        # A partial-year forecast cannot stand in for full-year ROE or growth.
        forecast_roe_pct = 0.0
        forecast_profit_growth_pct = float('nan')

    # Assumptions
    projection_years = int(_to_float(request_data.get('projectionYears'), 5))
    projection_years = max(1, min(projection_years, 20))

    # Growth: user override → sector-aware blend of EPS CAGR 3Y/5Y. The
    # suggestion is a transparent guardrail, not a substitute for an analyst
    # forecast or a segment forecast.
    terminal_growth = _to_float(request_data.get('terminalGrowth'), 3.0) / 100.0
    preliminary_archetype = sector_archetype(
        inputs.get('industry'), inputs.get('industry_screening_name'), is_bank=is_bank,
    )
    growth_suggestion = suggest_growth(
        preliminary_archetype,
        (inputs.get('eps_growth_3y') or {}).get('cagr'),
        (inputs.get('eps_growth_suggestion') or {}).get('cagr'),
        terminal_growth,
    )
    # A contemporaneous analyst profit forecast is more relevant than a
    # trailing CAGR for the first DCF year. Keep historical growth as a 40%
    # stabiliser and apply the sector-specific floor/ceiling already set by
    # the policy, so a single forecast cannot dominate the terminal model.
    if -20.0 <= forecast_profit_growth_pct <= 50.0:
        historical_growth = float(growth_suggestion['used'])
        analyst_growth = forecast_profit_growth_pct / 100.0
        blended_growth = 0.60 * analyst_growth + 0.40 * historical_growth
        growth_suggestion = {
            **growth_suggestion,
            'historical_used': historical_growth,
            'analyst_profit_growth': analyst_growth,
            'used': max(growth_suggestion['floor'], min(growth_suggestion['ceiling'], blended_growth)),
            'source': '60% vci_analyst_profit_growth + 40% historical_eps_cagr',
        }
    default_growth_pct = round(growth_suggestion['used'] * 100, 1)
    growth_override_pct = _to_float(request_data.get('revenueGrowth'), default_growth_pct)
    growth = growth_override_pct / 100.0
    # Capital costs: user overrides are accepted, otherwise derive Ke/WACC from
    # CAPM and the company's reported capital structure.
    balance_sheet_components = inputs.get('balance_sheet_components') or {}
    total_debt = max(0.0, _to_float(balance_sheet_components.get('total_debt')))
    market_cap = max(0.0, _to_float(inputs.get('market_cap')))
    debt_weight = total_debt / (total_debt + market_cap) if (total_debt + market_cap) > 0 else 0.0
    wacc_from_request = _to_float(request_data.get('wacc'), 0.0) / 100.0
    tax_rate = _to_float(request_data.get('taxRate'), 20.0) / 100.0
    wacc_suggestion = _suggest_wacc(
        symbol, is_bank=is_bank, tax_rate=tax_rate, debt_weight=debt_weight,
    )
    wacc = wacc_from_request if wacc_from_request > 0 else wacc_suggestion['wacc']
    required_return_from_request = _to_float(request_data.get('requiredReturn'), 0.0) / 100.0
    required_return = required_return_from_request if required_return_from_request > 0 else wacc_suggestion['ke']

    # Industry comparables: VCI screening industry peers (cached).
    screening_db_path = db_file("screening")
    screening_key = inputs.get('industry_screening_key')
    screening_name = inputs.get('industry_screening_name')

    rows: list[tuple[str, float, float, float]] = []
    comparables_source = 'sqlite.vci_screening (icbCodeLv2 cohort; symbol excluded)'
    comparables_group = {'type': 'vci_screening.icbCodeLv2', 'key': industry}

    effective_screening_key = screening_key
    effective_screening_name = screening_name

    if effective_screening_key:
        try:
            rows = peer_cache.get_rows(screening_db_path, str(effective_screening_key))
            comparables_group = {
                'type': 'vci_screening.icbCodeLv2',
                'key': str(effective_screening_key),
                'name': effective_screening_name,
            }
        except Exception:
            rows = []

    market_cap = max(0.0, _to_float(inputs.get('market_cap')))
    valuation_policy = build_valuation_policy(
        industry=industry,
        screening_industry_name=effective_screening_name,
        market_cap=market_cap,
        cohort_market_caps=[mcap for _sym, _pe, _pb, mcap in rows],
        is_bank=is_bank,
    )

    # ICB is the primary peer definition. Market-cap matching is relative to
    # the company, not an absolute market-wide tier: a VND10tn firm can be a
    # sector leader in one ICB cohort and a small player in another.
    eligible_rows = [row for row in rows if row[0] != inputs['symbol'] and row[3] > 0]
    strict_size_rows = [row for row in eligible_rows if market_cap > 0 and (market_cap / 3.0) <= row[3] <= (market_cap * 3.0)]
    expanded_size_rows = [row for row in eligible_rows if market_cap > 0 and (market_cap / 10.0) <= row[3] <= (market_cap * 10.0)]
    if len(strict_size_rows) >= 5:
        comparable_rows = strict_size_rows
        peer_cohort_used = 'same_icb_market_cap_0.33x_to_3x'
    elif len(expanded_size_rows) >= 5:
        comparable_rows = expanded_size_rows
        peer_cohort_used = 'same_icb_market_cap_0.10x_to_10x'
    else:
        comparable_rows = eligible_rows
        peer_cohort_used = 'same_icb_full_cohort_fallback'

    # PE/PB should use their own valid samples independently.
    pe_values_all = [pe for _sym, pe, _pb, _mcap in comparable_rows if 0 < pe <= 80]
    pb_values_all = [pb for _sym, _pe, pb, _mcap in comparable_rows if 0 < pb <= 20]

    # A size band can leave only a handful of peers, whose median is easily
    # skewed by one or two outliers (seven property peers gave P/B 2.85
    # against 0.73 for the full cohort). Shrink the band median toward the
    # full ICB cohort median, weighting the band by its sample size.
    def shrunk_median(values: list[float], full_values: list[float]) -> float | None:
        band, full = _median(values), _median(full_values)
        if band is None or full is None or comparable_rows is eligible_rows:
            return band if band is not None else full
        n = len(values)
        return (n * band + PEER_SHRINK_WEIGHT * full) / (n + PEER_SHRINK_WEIGHT)

    pe_values_cohort = [pe for _sym, pe, _pb, _mcap in eligible_rows if 0 < pe <= 80]
    pb_values_cohort = [pb for _sym, _pe, pb, _mcap in eligible_rows if 0 < pb <= 20]
    industry_median_pe = shrunk_median(pe_values_all, pe_values_cohort)
    industry_median_pb = shrunk_median(pb_values_all, pb_values_cohort)

    pe_sample_size = len(pe_values_all)
    pb_sample_size = len(pb_values_all)

    # Use a peer multiple as the default.  Including the company's current
    # multiple anchors the fair value to today's market price and becomes
    # circular when EPS/BVPS are derived from price ÷ multiple.
    archetype = valuation_policy['archetype']
    # Peer P/E is on trailing profit. Companies valued on next-year EPS need
    # the forward equivalent, or a year of growth is counted twice.
    use_forward_eps = archetype in {'technology', 'general', 'utility'} | NO_CASHFLOW_MODELS
    if partial:
        proxy = eps * (1 + growth)
        forecast_eps = (partial * forecast_eps + (1 - partial) * proxy
                        if forecast_eps > 0 and proxy > 0 else 0.0)
    peer_pe = float(industry_median_pe or 0.0)
    references = matched_peers(comparable_rows, date.today()) if use_forward_eps or forecast_eps > 0 else {}
    pe_factor = references.get('pe', {}).get('factor')
    if use_forward_eps:
        # A sparse sector uses its own long-run assumption, independent of the
        # issuer's growth override. Otherwise the EPS growth cancels exactly.
        peer_pe_used = peer_pe * (pe_factor or 1 / (1 + GROWTH_POLICY[archetype][0]))
        peer_basis = 'matched_ntm' if pe_factor else 'sector_growth_proxy'
    else:
        peer_pe_used = peer_pe
        peer_basis = 'trailing'
    pe_used = peer_pe_used
    pb_used = float(industry_median_pb) if industry_median_pb is not None else 0.0

    # ROE-based justified P/E is a quality adjustment, not a blanket leader
    # premium. It is a two-stage multiple on next-year EPS: the forecast
    # growth applies for the projection years, then the stable rate forever,
    # with payout implied by g / ROE in each stage. Using the high-growth
    # rate as a perpetuity made the multiple jump toward the cap whenever Ke
    # was only slightly above it. Cyclicals and property keep peer anchors.
    roe_pct_used = forecast_roe_pct if forecast_roe_pct > 0 else _to_float(inputs.get('screening_roe'))
    roe_decimal = roe_pct_used / 100.0
    roe_source = 'vci_analyst_forecast_roe' if forecast_roe_pct > 0 else str(inputs.get('roe_source') or 'vci_stats_financial.roe_ttm')
    stable_growth = min(terminal_growth, max(0.0, required_return - 0.01))
    justified_pe_fundamental = 0.0
    if archetype in {'technology', 'general', 'utility'} and roe_decimal > max(growth, stable_growth):
        justified_pe_fundamental = justified_forward_pe(
            roe=roe_decimal,
            cost_of_equity=required_return,
            high_growth=growth,
            stable_growth=stable_growth,
            years=projection_years,
        )
        justified_pe_fundamental = max(0.0, min(justified_pe_fundamental, 40.0))
    if justified_pe_fundamental > 0 and pe_used > 0:
        pe_used = 0.60 * justified_pe_fundamental + 0.40 * pe_used
        pe_method = '60% justified_pe_roe_growth + 40% icb_peer_median'
    elif justified_pe_fundamental > 0:
        pe_used = justified_pe_fundamental
        pe_method = 'justified_pe_roe_growth'
    else:
        pe_method = 'icb_peer_median' if pe_used > 0 else 'unavailable'

    # For lumpy earnings, give equal weight to sustainable and recent earnings.
    # Translate forward EPS to the trailing peer basis before combining them.
    normalized_roe = inputs.get('normalized_roe')
    cycle_forecast = False
    if (archetype in {'cyclical', 'real_estate'} and eps > 0 and bvps > 0
            and normalized_roe is not None and normalized_roe > 0):
        # Avoid capitalising a single project handover or a peak year forever.
        cycle_forecast = bool(not partial and forecast_eps > 0 and pe_factor)
        if cycle_forecast:
            peer_basis = 'cycle_matched_ntm'
        recent = forecast_eps * pe_factor if cycle_forecast else eps
        eps_for_pe = 0.5 * (bvps * normalized_roe + recent)
        pe_metric_label = 'eps_cycle_ntm' if cycle_forecast else 'eps_mid_cycle'
    elif use_forward_eps and forecast_eps > 0:
        eps_for_pe = float(forecast_eps)
        pe_metric_label = 'eps_ntm_partial' if partial else 'vci_analyst_eps_ntm'
    elif use_forward_eps and eps > 0:
        eps_for_pe = float(eps * (1.0 + growth))
        pe_metric_label = 'eps_ntm_proxy'
    else:
        eps_for_pe = float(eps)
        pe_metric_label = 'eps_ttm'
    justified_pe = float(eps_for_pe * pe_used) if eps_for_pe > 0 else 0.0

    # A company that earns more on its book value deserves a higher P/B:
    # P/B = (ROE - g) / (Ke - g). Financials use the forecast ROE, others the
    # through-cycle ROE. ROE at or below g gives zero, which is a real result
    # and still blended; falling back to the peer median there would value a
    # weak company above a slightly better one.
    # The Gordon multiple applies to current book. Match forward book only
    # with a forward peer multiple, then express that leg per unit of book today.
    forecast_book = 0.0 if partial else _to_float(selected_forecast.get('bvps'))
    pb_factor = references.get('pb', {}).get('factor')
    forward_pb = bool(archetype in NO_CASHFLOW_MODELS and pb_factor and forecast_book > 0 and bvps > 0)
    if forward_pb:
        pb_used *= pb_factor * forecast_book / bvps
    history = inputs.get('ratio_history') or {}
    book_history = history.get('pb', {})
    historic_pb = book_history.get('median') if book_history.get('count', 0) >= 12 else None
    if historic_pb and pb_used > 0:
        pb_used = 0.8 * pb_used + 0.2 * historic_pb
    peer_pb_used = pb_used
    pb_roe = roe_decimal if archetype in NO_CASHFLOW_MODELS else float(normalized_roe or 0.0)
    pb_roe_known = pb_roe != 0.0
    pb_fundamental_applies = pb_roe_known and required_return > stable_growth
    justified_pb_fundamental = 0.0
    if pb_fundamental_applies:
        justified_pb_fundamental = (pb_roe - stable_growth) / (required_return - stable_growth)
        justified_pb_fundamental = max(0.0, min(justified_pb_fundamental, 8.0))
    if pb_fundamental_applies and pb_used > 0:
        pb_used = 0.60 * justified_pb_fundamental + 0.40 * pb_used
        pb_method = '60% justified_pb_roe + 40% adjusted_pb_reference'
    elif justified_pb_fundamental > 0:
        pb_used = justified_pb_fundamental
        pb_method = 'justified_pb_roe'
    else:
        pb_method = 'icb_peer_median' if pb_used > 0 else 'unavailable'
    justified_pb = float(bvps * pb_used) if bvps > 0 else 0.0

    graham = 0.0
    if eps > 0 and bvps > 0:
        graham = float((22.5 * eps * bvps) ** 0.5)

    peers_detailed: list[dict] = []
    pe_peers: list[dict] = []
    pb_peers: list[dict] = []

    if include_lists:
        screening_peers: list[dict] = []
        if screening_key:
            try:
                screening_peers = load_peer_details(screening_db_path, str(screening_key), inputs['symbol'])
            except Exception:
                screening_peers = []

        peers_detailed = merge_peer_details(screening_peers, [])
        selected_symbols = {str(sym).upper() for sym, _pe, _pb, _mcap in comparable_rows if str(sym).upper() != inputs['symbol']}
        peers_detailed = [peer for peer in peers_detailed if str(peer.get('symbol') or '').upper() in selected_symbols]

        pe_peers = [
            {'symbol': str(peer['symbol']).upper(), 'pe': float(_to_float(peer.get('pe')))}
            for peer in peers_detailed
            if _to_float(peer.get('pe')) > 0 and _to_float(peer.get('pe')) <= 80
        ]
        pb_peers = [
            {'symbol': str(peer['symbol']).upper(), 'pb': float(_to_float(peer.get('pb')))}
            for peer in peers_detailed
            if _to_float(peer.get('pb')) > 0 and _to_float(peer.get('pb')) <= 20
        ]

    cashflow_components = inputs.get('cashflow_components') or {}
    operating_cf_base = _to_float(cashflow_components.get('operating_cf'))
    capex_net_base = _to_float(cashflow_components.get('capex_net'))
    interest_expense_base = abs(_to_float(cashflow_components.get('financial_expense')))
    interest_after_tax_base = interest_expense_base * (1.0 - tax_rate)
    depreciation_base = _to_float(cashflow_components.get('depreciation'))
    net_income_base = _to_float(cashflow_components.get('net_income')) or net_income_ttm

    # One trailing year swings with working capital and capex timing, so the
    # DCF base is the average of the trailing year and up to two prior years.
    #   FCFE = operating cash flow - capex + sustainable borrowing
    #   FCFF = operating cash flow - capex + after-tax interest
    base_periods = [cashflow_components] if cashflow_components.get('source', 'missing') != 'missing' else []
    base_periods += list(inputs.get('cashflow_history') or [])
    if base_periods:
        def average(field):
            return sum(_to_float(c.get(field)) for c in base_periods) / len(base_periods)
        operating_cf_base = average('operating_cf')
        capex_net_base = average('capex_net')
        depreciation_base = average('depreciation')
        interest_expense_base = sum(abs(_to_float(c.get('financial_expense'))) for c in base_periods) / len(base_periods)
        interest_after_tax_base = interest_expense_base * (1.0 - tax_rate)
        reported_borrowing = average('net_borrowing')
        group_profit_base = average('group_net_income')
    else:
        reported_borrowing = _to_float(cashflow_components.get('net_borrowing'))
        group_profit_base = net_income_ttm
    # Past borrowing cannot recur every year. At a stable capital structure
    # debt grows with the business, so only that much supports equity cash flow.
    net_borrowing_base = total_debt * stable_growth
    fcfe_base_total = operating_cf_base - capex_net_base + net_borrowing_base
    fcff_base_total = operating_cf_base - capex_net_base + interest_after_tax_base
    base_period_labels = [str(c.get('source')) for c in base_periods]
    # Two things lift cash flow for a while but not forever: spending less than
    # depreciation, and releasing working capital. The perpetuity therefore
    # assumes enough capex to replace assets, and no more cash than profit.
    replacement_gap = max(0.0, depreciation_base - capex_net_base)

    def terminal_factor(base_total, profit):
        if base_total <= 0:
            return 1.0
        return max(0.0, min(base_total - replacement_gap, profit) / base_total)

    fcfe_terminal_factor = terminal_factor(fcfe_base_total, group_profit_base)
    fcff_terminal_factor = terminal_factor(fcff_base_total, group_profit_base + interest_after_tax_base)

    fcfe_base_per_share = (fcfe_base_total / shares_outstanding) if shares_outstanding > 0 else 0.0
    fcff_base_per_share = (fcff_base_total / shares_outstanding) if shares_outstanding > 0 else 0.0

    fcfe_value, fcfe_details = _dcf_per_share(
        base_cashflow_per_share=float(fcfe_base_per_share),
        annual_growth=float(growth),
        discount_rate=float(required_return),
        terminal_growth_rate=float(terminal_growth),
        years=int(projection_years),
        terminal_factor=fcfe_terminal_factor,
    )
    fcff_enterprise_value, fcff_details = _dcf_per_share(
        base_cashflow_per_share=float(fcff_base_per_share),
        annual_growth=float(growth),
        discount_rate=float(wacc),
        terminal_growth_rate=float(terminal_growth),
        years=int(projection_years),
        terminal_factor=fcff_terminal_factor,
    )
    net_debt = _to_float(balance_sheet_components.get('net_debt'))
    net_debt_per_share = (net_debt / shares_outstanding) if shares_outstanding > 0 else 0.0
    # Under Vietnamese accounting, interest and dividends received are investing
    # cash flows, so operating cash flow leaves out what cash and long-term
    # stakes earn. Add those assets, and deduct the part of a consolidated group
    # that belongs to minority owners. FCFF also repays debt; FCFE does not,
    # because its cash flow is already after interest and borrowing.
    def per_share(field):
        return _to_float(balance_sheet_components.get(field)) / shares_outstanding if shares_outstanding > 0 else 0.0
    cash_per_share = per_share('cash')
    investments_per_share = per_share('long_term_investments')
    minority_per_share = per_share('minority_interest')
    debt_per_share = per_share('total_debt')
    fcfe_bridge = cash_per_share + investments_per_share - minority_per_share
    fcff_bridge = fcfe_bridge - debt_per_share
    # Independent cross-check only. A negative cash-flow base is not evidence
    # that expansion capex can be removed from future cash flows.
    ev_check = None
    ev_history = history.get('ev_to_ebitda', {})
    ebitda = [period['operating_ebitda'] for period in base_periods if period.get('operating_ebitda') is not None]
    if (archetype == 'cyclical' and ev_history.get('count', 0) >= 12
            and len(ebitda) >= 2 and median(ebitda) > 0 and shares_outstanding > 0):
        multiple = ev_history['median']
        ev_check = {'multiple': multiple, 'normalized_ebitda': median(ebitda),
                    'value': max(0.0, multiple * median(ebitda) / shares_outstanding + fcff_bridge),
                    'weight': 0}
    fcfe_operating_value = fcfe_value
    fcfe_value = max(0.0, fcfe_operating_value + fcfe_bridge) if fcfe_base_per_share > 0 else 0.0
    fcff_value = max(0.0, fcff_enterprise_value + fcff_bridge) if fcff_base_per_share > 0 else 0.0
    equity_bridge = {
        'cash_per_share': float(cash_per_share),
        'long_term_investments_per_share': float(investments_per_share),
        'minority_interest_per_share': float(minority_per_share),
        'debt_per_share': float(debt_per_share),
    }
    fcfe_details.update({
        **equity_bridge,
        'operating_value_per_share': float(fcfe_operating_value),
        'equity_value_per_share': float(fcfe_value),
    })
    fcff_details.update({
        **equity_bridge,
        'enterprise_value_per_share': float(fcff_enterprise_value),
        'net_debt': float(net_debt),
        'net_debt_per_share': float(net_debt_per_share),
        'equity_value_per_share': float(fcff_value),
    })

    # Cash-flow proxies are not valid distributable-cash models for banks.
    # Missing/non-positive operating cash flows do not imply liquidation value.
    model_diagnostics = {}
    for key, base, details in [('fcfe', fcfe_base_per_share, fcfe_details), ('fcff', fcff_base_per_share, fcff_details)]:
        applicable = archetype not in NO_CASHFLOW_MODELS
        # With negative book equity the company is in distress: a going-concern
        # perpetuity on its cash flow overstates equity value (AGM: 37,181 VND
        # fair value against a 1,400 VND price and negative equity).
        distressed = _to_float(inputs.get('parent_equity'), 0.0) < 0
        available = applicable and not distressed and shares_outstanding > 0 and base > 0 and details['result'] > 0
        notes = list(details.get('notes') or [])
        if distressed:
            notes.append('negative_equity_going_concern_dcf_excluded')
        if not applicable:
            notes.append(f'{archetype}_cashflow_proxy_not_applicable')
        if shares_outstanding <= 0:
            notes.append('shares_outstanding_missing')
        model_diagnostics[key] = {'applicable': applicable, 'available': available, 'notes': notes}
        if not available:
            if key == 'fcfe':
                fcfe_value = 0.0
                fcfe_details['equity_value_per_share'] = 0.0
            else:
                fcff_value = 0.0
                fcff_details['equity_value_per_share'] = 0.0

    valuations = {
        'fcfe': float(fcfe_value),
        'fcff': float(fcff_value),
        'justified_pe': float(justified_pe),
        'justified_pb': float(justified_pb),
        'graham': float(graham),
    }

    for key in ['justified_pe', 'justified_pb', 'graham']:
        model_diagnostics[key] = {'applicable': True, 'available': valuations[key] > 0, 'notes': []}

    # Use the sector policy unless the user explicitly chose a custom model
    # mix in the interface. This prevents an incidental default UI blend from
    # overriding a bank, property, or technology valuation policy.
    weights = request_data.get('modelWeights', {}) if request_data.get('useCustomWeights') else {}
    if not request_data.get('useCustomWeights'):
        weights = valuation_policy['model_weights'].copy()
    weights = {key: _to_float(value) if model_diagnostics.get(key, {}).get('available', True) else 0.0
               for key, value in weights.items()}

    weighted_avg = _compute_weighted_average(valuations, weights)
    # How much of the intended model mix actually produced a value. A blend
    # resting on one model, or on a small share of the policy weight, is
    # flagged so the interface can say so.
    intended_weight = sum(_to_float(w) for w in (valuation_policy['model_weights'] if not request_data.get('useCustomWeights') else (request_data.get('modelWeights') or {})).values())
    models_used = [key for key, w in weights.items() if _to_float(w) > 0 and _to_float(valuations.get(key)) > 0]
    used_weight = sum(_to_float(weights[key]) for key in models_used)
    model_coverage = {
        'models_used': models_used,
        'weight_share': round(used_weight / intended_weight, 4) if intended_weight > 0 else 0.0,
    }
    # Models that disagree by a wide margin make the average less meaningful.
    used_values = [_to_float(valuations[key]) for key in models_used]
    model_coverage['spread'] = round(max(used_values) / min(used_values), 2) if used_values else 0.0
    model_coverage['wide_spread'] = model_coverage['spread'] >= 2.5
    model_coverage['low'] = len(models_used) <= 1 or model_coverage['weight_share'] < 0.5
    valuations['weighted_average'] = float(weighted_avg)
    news_overlay = summarize_symbol_news_signal(default_news_db_path(), inputs['symbol'])
    news_context_target = float(weighted_avg * (1.0 + _to_float(news_overlay.get('adjustment_pct')))) if weighted_avg > 0 else 0.0

    scenarios = build_scenarios(
        base_values=valuations,
        weights=weights,
        fcfe_base=float(fcfe_base_per_share),
        fcff_base=float(fcff_base_per_share),
        fcfe_terminal_factor=fcfe_terminal_factor,
        fcff_terminal_factor=fcff_terminal_factor,
        fcfe_bridge=float(fcfe_bridge),
        fcff_bridge=float(fcff_bridge),
        years=int(projection_years),
        growth=float(growth),
        terminal_growth=float(terminal_growth),
        required_return=float(required_return),
        wacc=float(wacc),
        current_price=float(current_price),
        pb_roe=pb_roe if pb_fundamental_applies else None,
        pb_peer=peer_pb_used,
    )

    quality = None
    if include_quality:
        quality = _build_quality_score(
            inputs=inputs,
            pe_count=pe_sample_size,
            pb_count=pb_sample_size,
        )

    pe_values_export = pe_values_all[:comparable_list_limit]
    pb_values_export = pb_values_all[:comparable_list_limit]
    pe_peers_export = pe_peers[:comparable_list_limit]
    pb_peers_export = pb_peers[:comparable_list_limit]
    detailed_peers_export = peers_detailed[:comparable_list_limit]
    pe_truncated = len(pe_values_all) > len(pe_values_export)
    pb_truncated = len(pb_values_all) > len(pb_values_export)
    peers_detailed_truncated = len(peers_detailed) > len(detailed_peers_export)

    pe_summary = _summarize(pe_values_all, industry_median_pe)
    pb_summary = _summarize(pb_values_all, industry_median_pb)
    for summary, band, cohort in ((pe_summary, pe_values_all, pe_values_cohort), (pb_summary, pb_values_all, pb_values_cohort)):
        summary['median_size_band'] = _median(band)
        summary['median_full_cohort'] = _median(cohort)
        summary['full_cohort_count'] = len(cohort)
        summary['shrink_weight'] = PEER_SHRINK_WEIGHT if comparable_rows is not eligible_rows else 0

    if pe_sample_size > pe_summary.get('count', 0):
        pe_summary['count'] = int(pe_sample_size)
        pe_summary['median_computed'] = industry_median_pe
    if pb_sample_size > pb_summary.get('count', 0):
        pb_summary['count'] = int(pb_sample_size)
        pb_summary['median_computed'] = industry_median_pb

    # Fair value range: ±1 std dev of industry PE applied to EPS
    pe_std = pe_summary.get('std_dev') or 0.0
    pb_std = pb_summary.get('std_dev') or 0.0
    fair_value_range = None
    if eps_for_pe > 0 and pe_used > 0:
        fair_value_range = {
            'low_pe':  float(round(eps_for_pe * max(0.0, pe_used - pe_std), 2)),
            'mid_pe':  float(round(eps_for_pe * pe_used, 2)),
            'high_pe': float(round(eps_for_pe * (pe_used + pe_std), 2)),
            'pe_std':  float(round(pe_std, 2)),
        }
        if bvps > 0 and pb_used > 0:
            fair_value_range.update({
                'low_pb':  float(round(bvps * max(0.0, pb_used - pb_std), 2)),
                'mid_pb':  float(round(bvps * pb_used, 2)),
                'high_pb': float(round(bvps * (pb_used + pb_std), 2)),
                'pb_std':  float(round(pb_std, 2)),
            })

    target_price = inputs.get('target_price')
    export = {
        'market': {
            'current_price': float(current_price),
            'current_price_source': inputs['current_price_source'],
            'target_price': float(target_price) if target_price is not None else None,
            'news_context_target': float(news_context_target),
        },
        'comparables': {
            'industry': industry,
            'group': comparables_group,
            'peer_cohort_used': peer_cohort_used,
            'market_cap_tier': valuation_policy['market_cap_tier'],
            'icb_size_bucket': valuation_policy['icb_size_bucket'],
            'pe_ttm': {
                **pe_summary,
                'used': float(pe_used),
                'values': [float(v) for v in pe_values_export] if include_lists else [],
                'peers': pe_peers_export if include_lists else [],
                'truncated': bool(pe_truncated) if include_lists else False,
                'filter': {'min_exclusive': 0, 'max_inclusive': 80},
            },
            'pb': {
                **pb_summary,
                'used': float(pb_used),
                'values': [float(v) for v in pb_values_export] if include_lists else [],
                'peers': pb_peers_export if include_lists else [],
                'truncated': bool(pb_truncated) if include_lists else False,
                'filter': {'min_exclusive': 0, 'max_inclusive': 20},
            },
            'peers_detailed': detailed_peers_export if include_lists else [],
            'peers_detailed_truncated': bool(peers_detailed_truncated) if include_lists else False,
            'missing_multiple_policy': 'unavailable unless a supported fundamental multiple can be derived',
            'source': comparables_source,
            'null_handling': 'PE/PB samples exclude only NULL/invalid values for each metric independently',
        },
        'calculation': {
            'dcf_fcfe': {
                'cashflow_proxy': 'FCFE = operating_cf (cfa18) - capex_net + total_debt * stable_growth',
                'base_method': 'average of trailing year and up to two prior fiscal years',
                'base_periods': base_period_labels,
                'operating_cf': float(operating_cf_base),
                'net_income': float(net_income_base),
                'shares_outstanding': float(shares_outstanding),
                'depreciation': float(depreciation_base),
                'net_borrowing': float(net_borrowing_base),
                'reported_net_borrowing': float(reported_borrowing),
                'total_debt': float(total_debt),
                'replacement_gap': float(replacement_gap),
                'group_net_income': float(group_profit_base),
                'terminal_factor': float(fcfe_terminal_factor),
                'capex_net': float(capex_net_base),
                'base_cashflow_total': float(fcfe_base_total),
                'base_cashflow_per_share': float(fcfe_base_per_share),
                'inputs': {
                    'projection_years': int(projection_years),
                    'growth': float(growth),
                    'terminal_growth': float(terminal_growth),
                    'required_return': float(required_return),
                },
                'details': fcfe_details,
                'result': float(fcfe_value),
            },
            'dcf_fcff': {
                'cashflow_proxy': 'FCFF = operating_cf (cfa18) - capex_net + interest_after_tax',
                'base_method': 'average of trailing year and up to two prior fiscal years',
                'base_periods': base_period_labels,
                'operating_cf': float(operating_cf_base),
                'net_income': float(net_income_base),
                'depreciation': float(depreciation_base),
                'replacement_gap': float(replacement_gap),
                'group_net_income': float(group_profit_base),
                'terminal_factor': float(fcff_terminal_factor),
                'interest_expense': float(interest_expense_base),
                'interest_after_tax': float(interest_after_tax_base),
                'tax_rate': float(tax_rate),
                'capex_net': float(capex_net_base),
                'base_cashflow_total': float(fcff_base_total),
                'base_cashflow_per_share': float(fcff_base_per_share),
                'enterprise_value_per_share': float(fcff_enterprise_value),
                'net_debt': float(net_debt),
                'net_debt_per_share': float(net_debt_per_share),
                'equity_value_per_share': float(fcff_value),
                'inputs': {
                    'projection_years': int(projection_years),
                    'growth': float(growth),
                    'terminal_growth': float(terminal_growth),
                    'wacc': float(wacc),
                },
                'details': fcff_details,
                'result': float(fcff_value),
            },
            'justified_pe': {
                'eps_ttm': float(eps),
                'eps_metric_used': float(eps_for_pe),
                'eps_ntm': forecast_eps if forecast_eps > 0 else None,
                'partial_forecast_weight': partial,
                'cycle_eps': bvps * normalized_roe if pe_metric_label in {'eps_mid_cycle', 'eps_cycle_ntm'} else None,
                'eps_metric_label': pe_metric_label,
                'eps_source': inputs['eps_source'],
                'roe_used_pct': float(roe_pct_used),
                'roe_source': roe_source,
                'pe_used': float(pe_used),
                'peer_median_pe': float(peer_pe),
                'peer_pe_used': float(peer_pe_used),
                'peer_basis': peer_basis,
                'matched_peers': references.get('pe', {}),
                'peer_pe_is_forward': bool(use_forward_eps),
                'normalized_roe': float(normalized_roe) if normalized_roe is not None else None,
                'fundamental_applies': archetype in {'technology', 'general', 'utility'},
                'stable_growth': float(stable_growth),
                'fundamental_pe': float(justified_pe_fundamental),
                'method': pe_method,
                'formula': f'{pe_metric_label} * pe_used',
                'result': float(justified_pe),
            },
            'justified_pb': {
                'bvps': float(bvps),
                'bvps_source': inputs['bvps_source'],
                'pb_used': float(pb_used),
                'peer_median_pb': float(industry_median_pb or 0.0),
                'peer_pb_used': peer_pb_used,
                'historical_pb': historic_pb if peer_pb_used > 0 else None,
                'peer_pb_ntm': (industry_median_pb or 0) * pb_factor if forward_pb else None,
                'bvps_ntm': forecast_book or None,
                'peer_basis': 'matched_ntm' if forward_pb else 'current',
                'matched_peers': references.get('pb', {}),
                'fundamental_applies': bool(pb_fundamental_applies),
                'roe_used': float(pb_roe),
                'fundamental_pb': float(justified_pb_fundamental),
                'method': pb_method,
                'formula': 'bvps * pb_used',
                'result': float(justified_pb),
            },
        },
        'list_limit': comparable_list_limit,
        'include_lists': bool(include_lists),
        'scenarios': scenarios,
        'quality': quality,
        'inputs_sources': {
            'eps_ttm': inputs['eps_source'],
            'bvps': inputs['bvps_source'],
            'current_price': inputs['current_price_source'],
            'shares_outstanding': 'vci_stats_financial.shares',
            'net_income_ttm': inputs.get('net_income_source', 'missing'),
            'cashflow_components': (cashflow_components.get('source') or 'missing'),
            'balance_sheet_components': (balance_sheet_components.get('source') or 'missing'),
            'valuation_policy': valuation_policy,
            'analyst_forecast': analyst_forecast,
            'news_overlay': news_overlay,
        },
    }

    fcfe_inputs_legacy = {
        'operatingCF': float(operating_cf_base),
        'netIncome': float(net_income_base),
        'depreciation': float(depreciation_base),
        'fixedCapitalInvestment': float(capex_net_base),
        'netBorrowing': float(net_borrowing_base),
        'sharesOutstanding': float(shares_outstanding),
    }
    fcff_inputs_legacy = {
        'operatingCF': float(operating_cf_base),
        'netIncome': float(net_income_base),
        'depreciation': float(depreciation_base),
        'interestExpense': float(interest_expense_base),
        'interestAfterTax': float(interest_after_tax_base),
        'fixedCapitalInvestment': float(capex_net_base),
        'sharesOutstanding': float(shares_outstanding),
    }
    fcfe_details['inputs'] = fcfe_inputs_legacy
    fcff_details['inputs'] = fcff_inputs_legacy

    return {
        'success': True,
        'symbol': inputs['symbol'],
        'is_bank': is_bank,
        'target_price': float(target_price) if target_price is not None else None,
        'valuations': valuations,
        'fair_value_range': fair_value_range,
        'model_diagnostics': model_diagnostics,
        'fcfe_details': fcfe_details,
        'fcff_details': fcff_details,
        'scenarios': scenarios,
        'quality': quality,
        'news_overlay': {
            **news_overlay,
            'fundamental_target': float(weighted_avg),
            'context_target': float(news_context_target),
        },
        'wacc_suggestion': wacc_suggestion,
        'inputs': {
            'current_price': float(current_price),
            'eps_ttm': float(eps),
            'eps_source': inputs['eps_source'],
            'bvps': float(bvps),
            'is_bank': is_bank,
            'industry': industry,
            'industry_median_pe_ttm_used': float(pe_used),
            'industry_median_pb_used': float(pb_used),
            'pe_method': pe_method,
            'pb_method': pb_method,
            'industry_pe_sample_size': int(pe_sample_size),
            'industry_pb_sample_size': int(pb_sample_size),
            'sf_pe': float(inputs.get('sf_pe') or 0.0),
            'sf_pb': float(inputs.get('sf_pb') or 0.0),
            'shares_outstanding': float(shares_outstanding),
            'net_income_ttm': float(net_income_ttm),
            'fcfe_base_per_share': float(fcfe_base_per_share),
            'fcff_base_per_share': float(fcff_base_per_share),
            'cashflow_components': cashflow_components,
            'balance_sheet_components': balance_sheet_components,
            'capital_structure': {
                'market_cap': float(market_cap),
                'total_debt': float(total_debt),
                'debt_weight': float(debt_weight),
            },
            'valuation_policy': valuation_policy,
            'eps_ttm_current': float(eps),
            'eps_history_yearly': inputs.get('eps_history_yearly', []),
            'eps_growth_3y': inputs.get('eps_growth_3y'),
            'eps_growth_suggestion': inputs.get('eps_growth_suggestion'),
            'growth_suggestion': growth_suggestion,
            'analyst_forecast': analyst_forecast,
            'ratio_history': history,
            'ev_ebitda_check': ev_check,
            'forecast_eps_used_for_pe': float(forecast_eps) if cycle_forecast or pe_metric_label in {'vci_analyst_eps_ntm', 'eps_ntm_partial'} else None,
            'forecast_roe_used': float(forecast_roe_pct) if forecast_roe_pct > 0 else None,
            'growth_used': float(round(growth * 100, 2)),
            'wacc_used': float(round(wacc * 100, 2)),
            'model_weights': weights,
        },
        'model_coverage': model_coverage,
        'export': export,
    }




def calculate_sensitivity(symbol: str, request_data: dict) -> dict:
    """FCFF value per share across WACC and growth, on the main model's inputs."""
    request_data = validate_valuation_request(request_data)
    request = dict(request_data)
    if request_data.get('baseWacc') is not None:
        request['wacc'] = request_data['baseWacc']
    if request_data.get('baseGrowth') is not None:
        request['revenueGrowth'] = request_data['baseGrowth']
    valuation = calculate_valuation(symbol, request)
    if not valuation.get('success'):
        return valuation
    diagnostic = valuation['model_diagnostics']['fcff']
    if not diagnostic['available']:
        reason = 'not applicable to this type of company' if not diagnostic['applicable'] else 'not available'
        return {'success': False, 'symbol': valuation['symbol'], 'error': f'FCFF cash flow is {reason}'}

    details = valuation['fcff_details']
    base_wacc, base_growth = details['discount_rate'], details['annual_growth']
    bridge = (details['cash_per_share'] + details['long_term_investments_per_share']
              - details['minority_interest_per_share'] - details['debt_per_share'])
    steps = (-0.02, -0.01, 0.0, 0.01, 0.02)
    wacc_axis = [round((base_wacc + step) * 100.0, 2) for step in steps]
    growth_axis = [round((base_growth + step) * 100.0, 2) for step in steps]
    matrix = []
    for wacc_step in steps:
        row = []
        for growth_step in steps:
            value, _ = _dcf_per_share(
                details['base_cashflow_per_share'], base_growth + growth_step, base_wacc + wacc_step,
                details['terminal_growth'], details['years'], details['terminal_factor'],
            )
            row.append(float(round(max(0.0, value + bridge), 4)))
        matrix.append(row)
    return {
        'success': True,
        'symbol': valuation['symbol'],
        'wacc_axis': wacc_axis,
        'growth_axis': growth_axis,
        'matrix': matrix,
        'eps_used': valuation['inputs']['eps_ttm'],
        'fcff_per_share_used': details['base_cashflow_per_share'],
        'base_wacc': round(base_wacc * 100.0, 2),
        'base_growth': round(base_growth * 100.0, 2),
        'terminal_growth': round(details['terminal_growth'] * 100.0, 2),
        'projection_years': details['years'],
        'source': 'valuation_service._dcf_per_share',
    }
