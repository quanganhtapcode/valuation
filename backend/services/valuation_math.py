from __future__ import annotations

import math
import statistics


def _to_float(value, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        result = float(value)
        return result if math.isfinite(result) else default
    except Exception:
        return default


def _median(values: list[float]) -> float | None:
    if not values:
        return None
    values = sorted(float(v) for v in values)
    n = len(values)
    mid = n // 2
    if n % 2 == 1:
        return values[mid]
    return (values[mid - 1] + values[mid]) / 2.0


def _summarize(values: list[float], computed_median: float | None) -> dict:
    if not values:
        return {
            'count': 0,
            'min': None,
            'max': None,
            'median_computed': computed_median,
            'std_dev': None,
        }
    std = float(statistics.stdev(values)) if len(values) >= 2 else None
    return {
        'count': len(values),
        'min': float(min(values)),
        'max': float(max(values)),
        'median_computed': computed_median,
        'std_dev': std,
    }


def _dcf_per_share(
    base_cashflow_per_share: float,
    annual_growth: float,
    discount_rate: float,
    terminal_growth_rate: float,
    years: int,
    terminal_factor: float = 1.0,
) -> tuple[float, dict]:
    """Two-part DCF. ``terminal_factor`` scales the cash flow that enters the
    perpetuity, for companies whose capex is below what replaces their assets.
    """
    details = {
        'base_cashflow_per_share': float(base_cashflow_per_share),
        'annual_growth': float(annual_growth),
        'discount_rate': float(discount_rate),
        'terminal_growth': float(terminal_growth_rate),
        'years': int(years),
        'pv_sum': 0.0,
        'terminal_value': 0.0,
        'terminal_value_discounted': 0.0,
        'result': 0.0,
        'notes': [],
    }

    if not all(math.isfinite(float(value)) for value in (base_cashflow_per_share, annual_growth, discount_rate, terminal_growth_rate, years)) or not 1 <= years <= 20 or int(years) != years or annual_growth <= -1:
        details['notes'].append('invalid_dcf_assumptions')
        return 0.0, details
    if base_cashflow_per_share <= 0:
        details['notes'].append('non_positive_base_cashflow (requires normalized cash-flow forecasts)')
        return 0.0, details
    if discount_rate <= 0:
        details['notes'].append('discount_rate<=0 (invalid)')
        return 0.0, details

    growth = terminal_growth_rate
    if growth >= discount_rate:
        growth = max(0.0, discount_rate - 0.01)
        details['notes'].append('terminal_growth adjusted to keep (r > g)')
    if growth < 0:
        growth = 0.0
        details['notes'].append('terminal_growth clamped to 0')

    # Growth fades linearly from the forecast rate in year 1 toward the
    # terminal rate, instead of holding the high rate and then dropping to
    # the perpetuity rate in one step.
    pv_sum = 0.0
    cashflows = []
    cf_t = float(base_cashflow_per_share)
    for year in range(1, years + 1):
        growth_t = annual_growth + (growth - annual_growth) * (year - 1) / years
        cf_t = float(cf_t * (1.0 + growth_t))
        pv_t = float(cf_t / ((1.0 + discount_rate) ** year))
        pv_sum += pv_t
        cashflows.append({'t': year, 'growth': growth_t, 'cashflow': cf_t, 'pv': pv_t})

    cf_n = cf_t
    terminal_value = float((cf_n * terminal_factor * (1.0 + growth)) / (discount_rate - growth))
    tv_disc = float(terminal_value / ((1.0 + discount_rate) ** years))
    result = float(pv_sum + tv_disc)

    details['pv_sum'] = float(pv_sum)
    details['terminal_value'] = float(terminal_value)
    details['terminal_value_discounted'] = float(tv_disc)
    details['cashflows'] = cashflows
    details['terminal_growth_used'] = float(growth)
    details['terminal_factor'] = float(terminal_factor)
    details['result'] = float(result)
    details['terminal_value_share'] = tv_disc / result if result > 0 else 0.0
    return result, details


def justified_forward_pe(
    roe: float,
    cost_of_equity: float,
    high_growth: float,
    stable_growth: float,
    years: int,
) -> float:
    """Two-stage justified P/E on next-year EPS.

    Earnings grow at ``high_growth`` for ``years`` years, then at
    ``stable_growth`` forever. Payout in each stage is what the growth
    requires: 1 - g / ROE. Only the stable rate enters the perpetuity, so
    the multiple stays finite when high growth is close to Ke. Returns 0
    when the inputs do not support a meaningful multiple.
    """
    ke, g1, gs = float(cost_of_equity), float(high_growth), float(stable_growth)
    if roe <= 0 or ke <= gs or gs < 0 or years < 1 or g1 <= -1:
        return 0.0
    payout_high = max(0.0, min(1.0, 1.0 - g1 / roe))
    payout_stable = max(0.0, min(1.0, 1.0 - gs / roe))
    value = 0.0
    for t in range(1, years + 1):
        value += payout_high * (1.0 + g1) ** (t - 1) / (1.0 + ke) ** t
    eps_after = (1.0 + g1) ** (years - 1) * (1.0 + gs)
    value += payout_stable * eps_after / (ke - gs) / (1.0 + ke) ** years
    return max(0.0, value)


def _compute_weighted_average(valuations: dict, weights: dict) -> float:
    total_val = 0.0
    total_weight = 0.0
    for key, weight in (weights or {}).items():
        val = _to_float(valuations.get(key))
        weight_value = _to_float(weight)
        if val > 0 and weight_value > 0:
            total_val += val * weight_value
            total_weight += weight_value
    return (total_val / total_weight) if total_weight > 0 else 0.0


def _quality_grade(score: float) -> str:
    score_value = _to_float(score)
    if score_value >= 85:
        return 'A'
    if score_value >= 70:
        return 'B'
    if score_value >= 55:
        return 'C'
    if score_value >= 40:
        return 'D'
    return 'F'


def _build_quality_score(inputs: dict, pe_count: int, pb_count: int) -> dict:
    checks: list[dict] = []

    def add_check(name: str, passed: bool, points: int, detail: str = ''):
        checks.append(
            {
                'name': name,
                'passed': bool(passed),
                'points': int(points if passed else 0),
                'max_points': int(points),
                'detail': detail,
            }
        )

    eps_ok = _to_float(inputs.get('eps_ttm')) > 0
    bvps_ok = _to_float(inputs.get('bvps')) > 0
    shares_ok = _to_float(inputs.get('shares_outstanding')) > 0
    screening_group_ok = bool(inputs.get('industry_screening_key'))

    add_check('eps_ttm_available', eps_ok, 20, inputs.get('eps_source', 'missing'))
    add_check('bvps_available', bvps_ok, 15, inputs.get('bvps_source', 'missing'))
    add_check('shares_outstanding_available', shares_ok, 10, 'vci_stats_financial.shares')
    add_check('pe_peer_sample_ge_10', int(pe_count) >= 10, 15, f'count={int(pe_count)}')
    add_check('pb_peer_sample_ge_10', int(pb_count) >= 10, 15, f'count={int(pb_count)}')
    add_check('screening_industry_group_available', screening_group_ok, 10, str(inputs.get('industry_screening_key') or ''))

    total_points = int(sum(int(check.get('points', 0)) for check in checks))
    max_points = int(sum(int(check.get('max_points', 0)) for check in checks))
    pct = (100.0 * total_points / max_points) if max_points > 0 else 0.0

    return {
        'score': float(round(pct, 2)),
        'grade': _quality_grade(pct),
        'raw_points': total_points,
        'max_points': max_points,
        'checks': checks,
    }


def scenario_assumptions(growth: float, terminal_growth: float, required_return: float, wacc: float) -> dict:
    """Bear, base and bull inputs around the base case."""
    return {
        'bear': {'growth': max(-0.10, growth - 0.02), 'terminal_growth': max(0.0, terminal_growth - 0.005),
                 'required_return': min(0.35, required_return + 0.01), 'wacc': min(0.35, wacc + 0.01)},
        'base': {'growth': growth, 'terminal_growth': terminal_growth,
                 'required_return': required_return, 'wacc': wacc},
        'bull': {'growth': min(0.30, growth + 0.02), 'terminal_growth': min(0.08, terminal_growth + 0.005),
                 'required_return': max(0.05, required_return - 0.01), 'wacc': max(0.05, wacc - 0.01)},
    }


def build_scenarios(
    *,
    base_values: dict,
    weights: dict,
    fcfe_base: float,
    fcff_base: float,
    fcfe_terminal_factor: float,
    fcff_terminal_factor: float,
    fcfe_bridge: float,
    fcff_bridge: float,
    years: int,
    growth: float,
    terminal_growth: float,
    required_return: float,
    wacc: float,
    current_price: float,
    pb_roe: float | None = None,
    pb_peer: float = 0.0,
) -> dict:
    """Value the company under bear, base and bull assumptions.

    Every case uses exactly the models that produced a value in the base case.
    A DCF that debt wipes out in the bear case counts as zero; dropping it
    would let the bear value exceed the base value.
    """
    models = [key for key, weight in weights.items() if _to_float(weight) > 0 and _to_float(base_values.get(key)) > 0]
    total_weight = sum(_to_float(weights[key]) for key in models)
    result = {}
    for name, case in scenario_assumptions(growth, terminal_growth, required_return, wacc).items():
        vals = {key: _to_float(base_values.get(key)) for key in ('fcfe', 'fcff', 'justified_pe', 'justified_pb', 'graham')}
        for key, base, factor, bridge, rate in (
            ('fcfe', fcfe_base, fcfe_terminal_factor, fcfe_bridge, case['required_return']),
            ('fcff', fcff_base, fcff_terminal_factor, fcff_bridge, case['wacc']),
        ):
            if vals[key] > 0:
                operating, _ = _dcf_per_share(base, case['growth'], rate, case['terminal_growth'], years, factor)
                vals[key] = max(0.0, operating + bridge)
        # Stress earnings and the discount rate independently from book returns.
        # Hold the peer book leg fixed; recompute the fundamental leg at scenario ROE.
        direction = {'bear': -1, 'base': 0, 'bull': 1}[name]
        stable = min(terminal_growth, max(0.0, required_return - 0.01))
        spread = required_return - stable
        # Keep a positive spread even for very low user-supplied discount rates.
        delta = min(0.01, 0.5 * spread)
        rate_factor = spread / (spread - direction * delta) if spread > 0 else 1.0
        pe_factor = (1 + direction * 0.02) * rate_factor
        pb_factor = rate_factor
        if pb_roe is not None and spread > 0:
            def book_multiple(shift):
                justified = min(8.0, max(0.0, (pb_roe + shift * 0.01 - stable) / (spread - shift * delta)))
                return 0.6 * justified + 0.4 * pb_peer if pb_peer > 0 else justified
            if book_multiple(0) > 0:
                pb_factor = book_multiple(direction) / book_multiple(0)
            case['pb_roe'] = pb_roe + direction * 0.01
        case.update(multiple_factor=pe_factor, pe_factor=pe_factor, pb_factor=pb_factor,
                    eps_shock=direction * 0.02, multiple_ke=required_return - direction * delta)
        vals['justified_pe'] *= pe_factor
        vals['justified_pb'] *= pb_factor
        weighted = sum(vals[key] * _to_float(weights[key]) for key in models) / total_weight if total_weight > 0 else 0.0
        vals['weighted_average'] = weighted
        result[name] = {
            'name': name,
            'assumptions': {key: float(value) for key, value in case.items()},
            'valuations': {key: float(value) for key, value in vals.items()},
            'upside_pct': (weighted / current_price - 1.0) * 100.0 if current_price > 0 and weighted > 0 else 0.0,
        }
    return result
