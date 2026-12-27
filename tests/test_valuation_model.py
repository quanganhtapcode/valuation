import unittest
from datetime import date
from unittest.mock import patch

from backend.services import valuation
from backend.services.valuation_inputs import next_twelve_months
from backend.services.valuation_math import _dcf_per_share, build_scenarios

WACC = {'wacc': 0.11, 'ke': 0.13, 'beta': 1.0, 'rf': 0.045, 'erp': 0.09, 'debt_weight': 0.2,
        'cost_of_debt': 0.08, 'is_fallback': False}


def company(**changes):
    period = {'net_income': 1000.0, 'group_net_income': 1000.0, 'operating_cf': 1200.0, 'capex_net': 300.0, 'depreciation': 300.0,
              'net_borrowing': 900.0, 'financial_expense': 100.0, 'source': 'vci_fs.ttm', 'period_year': 2026}
    base = {
        'success': True, 'symbol': 'AAA', 'industry': 'Thực phẩm', 'industry_screening_key': None,
        'industry_screening_name': None, 'is_bank': False, 'current_price': 100.0, 'current_price_source': 'test',
        'target_price': None, 'eps_ttm': 10.0, 'eps_source': 'test', 'bvps': 50.0, 'bvps_source': 'test',
        'market_cap': 10_000.0, 'shares_outstanding': 100.0, 'net_income_ttm': 1000.0, 'cashflow_components': period,
        'cashflow_history': [], 'parent_equity': 5000.0, 'normalized_roe': 0.2, 'screening_roe': 20.0,
        'analyst_forecast': {}, 'eps_growth_3y': {'cagr': 0.08}, 'eps_growth_suggestion': {'cagr': 0.08},
        'balance_sheet_components': {'cash': 500.0, 'total_debt': 1000.0, 'net_debt': 500.0,
                                     'minority_interest': 200.0, 'long_term_investments': 300.0},
    }
    base.update(changes)
    return base


def value(inputs, request=None, peers=()):
    with patch.object(valuation, 'load_inputs', return_value=inputs), \
         patch.object(valuation, '_suggest_wacc', return_value=WACC), \
         patch.object(valuation.peer_cache, 'get_rows', return_value=list(peers)), \
         patch.object(valuation, 'summarize_symbol_news_signal', return_value={}):
        return valuation.calculate_valuation('AAA', request or {})


class CashFlowModelTests(unittest.TestCase):
    def test_borrowing_is_what_stable_leverage_supports(self):
        calc = value(company())['export']['calculation']['dcf_fcfe']
        self.assertAlmostEqual(calc['net_borrowing'], 1000.0 * 0.03)
        self.assertEqual(calc['reported_net_borrowing'], 900.0)

    def test_equity_bridges(self):
        out = value(company())
        fcfe, fcff = out['fcfe_details'], out['fcff_details']
        self.assertAlmostEqual(out['valuations']['fcfe'], fcfe['result'] + 5 + 3 - 2)
        self.assertAlmostEqual(out['valuations']['fcff'], fcff['result'] + 5 + 3 - 2 - 10)

    def test_perpetuity_replaces_assets(self):
        low = company()
        low['cashflow_components'] = {**low['cashflow_components'], 'capex_net': 100.0}
        details = value(low)['fcff_details']
        base = 1200.0 - 100.0 + 80.0
        self.assertAlmostEqual(details['terminal_factor'], 1 - 200.0 / base)
        plain, _ = _dcf_per_share(base / 100, details['annual_growth'], 0.11, 0.03, 5)
        self.assertLess(details['result'], plain)
        self.assertEqual(value(company())['fcff_details']['terminal_factor'], 1.0)

    def test_perpetuity_does_not_exceed_profit(self):
        rich = company()
        rich['cashflow_components'] = {**rich['cashflow_components'], 'operating_cf': 5000.0}
        details = value(rich)['fcff_details']
        self.assertAlmostEqual(details['terminal_factor'], (1000.0 + 80.0) / (5000.0 - 300.0 + 80.0))


class MultipleTests(unittest.TestCase):
    PEERS = [(f'P{i}', 11.0, 1.0, 10_000.0) for i in range(6)]

    def test_peer_pe_is_converted_to_forward(self):
        calc = value(company(industry_screening_key='1'), {'revenueGrowth': 10}, self.PEERS)
        pe = calc['export']['calculation']['justified_pe']
        self.assertEqual(pe['peer_median_pe'], 11.0)
        self.assertAlmostEqual(pe['peer_pe_used'], 10.0)

    def test_pb_rises_continuously_with_roe(self):
        def pb(roe):
            out = value(company(industry_screening_key='1', normalized_roe=roe), None, self.PEERS)
            return out['export']['calculation']['justified_pb']['pb_used']
        self.assertAlmostEqual(pb(0.0299), pb(0.0301), places=2)
        self.assertLess(pb(0.05), pb(0.25))


class ScenarioTests(unittest.TestCase):
    def test_wiped_out_dcf_stays_in_the_bear_case(self):
        cases = build_scenarios(
            base_values={'fcff': 5.0, 'justified_pe': 100.0}, weights={'fcff': 50, 'justified_pe': 50},
            fcfe_base=0, fcff_base=1.0, fcfe_terminal_factor=1, fcff_terminal_factor=1, fcfe_bridge=0,
            fcff_bridge=-10.0, years=5, growth=0.05, terminal_growth=0.03, required_return=0.12, wacc=0.10,
            current_price=50,
        )
        values = [cases[name]['valuations']['weighted_average'] for name in ('bear', 'base', 'bull')]
        self.assertEqual(values, sorted(values))
        self.assertLess(values[0], 60)

    def test_base_scenario_equals_headline(self):
        out = value(company())
        self.assertAlmostEqual(out['scenarios']['base']['valuations']['weighted_average'],
                               out['valuations']['weighted_average'])


class ForecastTests(unittest.TestCase):
    YEARS = [{'year': 2026, 'is_forecast': True, 'eps': 100.0, 'roe': 20.0, 'profit_growth': 40.0},
             {'year': 2027, 'is_forecast': True, 'eps': 120.0, 'roe': 18.0, 'profit_growth': 20.0}]

    def test_blend_moves_to_next_year(self):
        self.assertLess(next_twelve_months(self.YEARS, date(2026, 1, 2))['eps'], 101)
        self.assertGreater(next_twelve_months(self.YEARS, date(2026, 12, 27))['eps'], 119)
        self.assertEqual(next_twelve_months(self.YEARS[:1], date(2026, 12, 27))['eps'], 100.0)
        self.assertIsNone(next_twelve_months(self.YEARS, date(2029, 1, 1)))


if __name__ == '__main__':
    unittest.main()
