import sqlite3
import tempfile
import unittest
from datetime import date
from unittest.mock import patch

from backend.services import valuation
from backend.services.valuation_inputs import next_twelve_months
from backend.services.valuation_reference import implied_book, matched_peers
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
        self.assertAlmostEqual(pe['peer_pe_used'], 11 / 1.08)
        self.assertEqual(pe['peer_basis'], 'sector_growth_proxy')

    def test_growth_cannot_cancel_against_the_same_peer_multiple(self):
        inputs = company(is_bank=True, industry_screening_key='1')
        low, high = [value(inputs, {'revenueGrowth': g}, self.PEERS) for g in (5, 10)]
        self.assertAlmostEqual(high['valuations']['justified_pe'] / low['valuations']['justified_pe'],
                               1.1 / 1.05)

    def test_matched_forward_and_current_book_are_not_double_counted(self):
        selected = {'eps': 12, 'roe': 20, 'bvps': 60, 'blend': {'2026': 0.2, '2027': 0.8}}
        inputs = company(is_bank=True, industry_screening_key='1', analyst_forecast={'selected': selected})
        with patch.object(valuation, 'matched_peers', return_value={'pe': {'factor': .8}, 'pb': {'factor': .9}}):
            out = value(inputs, None, self.PEERS)
        self.assertAlmostEqual(out['valuations']['justified_pe'], 12 * 11 * .8)
        self.assertAlmostEqual(out['valuations']['justified_pb'], .6 * 50 * 1.7 + .4 * 60 * .9)
        self.assertEqual(out['inputs']['forecast_eps_used_for_pe'], 12)

    def test_cycle_smooths_windfalls_without_reviving_losses(self):
        for eps, expected in [(30, 20), (-1, 0)]:
            inputs = company(industry='Bất động sản', industry_screening_key='1', eps_ttm=eps)
            out = value(inputs, None, self.PEERS)
            self.assertAlmostEqual(out['valuations']['justified_pe'], expected * 11)

    def test_history_needs_twelve_positive_quarters(self):
        for n, expected in [(11, 1), (12, 1.2)]:
            inputs = company(industry_screening_key='1', ratio_history={'pb': {'count': n, 'median': 2}})
            out = value(inputs, None, self.PEERS)
            self.assertAlmostEqual(out['export']['calculation']['justified_pb']['peer_pb_used'], expected)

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

    def test_roe_scenarios_move_book_separately_from_earnings(self):
        cases = value(company())['scenarios']
        self.assertLess(cases['bear']['assumptions']['pb_factor'], 1)
        self.assertGreater(cases['bull']['assumptions']['pb_factor'], 1)
        self.assertNotEqual(cases['bear']['assumptions']['pb_factor'], cases['bear']['assumptions']['pe_factor'])

    def test_base_scenario_equals_headline(self):
        out = value(company())
        self.assertAlmostEqual(out['scenarios']['base']['valuations']['weighted_average'],
                               out['valuations']['weighted_average'])


class ForecastTests(unittest.TestCase):
    YEARS = [{'year': 2026, 'is_forecast': True, 'eps': 100.0, 'roe': 20.0, 'profit_growth': 40.0},
             {'year': 2027, 'is_forecast': True, 'eps': 120.0, 'roe': 18.0, 'profit_growth': 20.0}]

    def test_paired_peers_reject_mismatched_prices_and_sparse_samples(self):
        with tempfile.NamedTemporaryFile() as file, patch(
            'backend.services.valuation_reference.db_file', return_value=file.name
        ):
            peers = [(f'P{i}', 10, 2, 1000) for i in range(6)]
            with sqlite3.connect(file.name) as db:
                db.execute('CREATE TABLE vci_financial_data_years '
                           '(ticker, year, is_forecast, eps, pe, pb, fetched_at)')
                for symbol, *_ in peers:
                    db.execute('INSERT INTO vci_financial_data_years VALUES (?,2026,1,10,10,2,NULL)', (symbol,))
                    db.execute('INSERT INTO vci_financial_data_years VALUES (?,2027,1,20,?,1,NULL)',
                               (symbol, 8 if symbol == 'P0' else 5))
            db.close()
            result = matched_peers(peers, date(2026, 12, 31))
            self.assertEqual(result['pe']['count'], 5)
            self.assertNotIn('P0', result['pe']['symbols'])
            self.assertAlmostEqual(result['pe']['factor'], 0.5)
            self.assertAlmostEqual(result['pb']['factor'], 0.5)
            self.assertIsNone(matched_peers(peers[:-1], date(2026, 12, 31))['pe']['factor'])

    def test_partial_year_is_labelled_and_current_book_is_preserved(self):
        selected = next_twelve_months(self.YEARS[:1], date(2026, 4, 1))
        out = value(company(analyst_forecast={'selected': selected}))
        calculation = out['export']['calculation']
        self.assertEqual(calculation['justified_pe']['eps_metric_label'], 'eps_ntm_partial')
        self.assertIsNone(calculation['justified_pb']['bvps_ntm'])
        self.assertLess(calculation['justified_pe']['eps_metric_used'], 100)

    def test_calendar_and_implied_book(self):
        self.assertEqual(next_twelve_months(self.YEARS, date(2026, 12, 31))['eps'], 120)
        leap = [dict(row, year=row['year'] - 2) for row in self.YEARS]
        self.assertAlmostEqual(next_twelve_months(leap, date(2024, 7, 1))['eps'], 110)
        self.assertAlmostEqual(implied_book({'eps': 10, 'pe': 12, 'pb': 2}), 60)
        self.assertIsNone(implied_book({'eps': 10, 'pe': 12, 'pb': 0}))

    def test_blend_moves_to_next_year(self):
        self.assertLess(next_twelve_months(self.YEARS, date(2026, 1, 2))['eps'], 101)
        self.assertGreater(next_twelve_months(self.YEARS, date(2026, 12, 27))['eps'], 119)
        self.assertEqual(next_twelve_months(self.YEARS[:1], date(2026, 12, 27))['eps'], 100.0)
        self.assertIsNone(next_twelve_months(self.YEARS, date(2029, 1, 1)))


if __name__ == '__main__':
    unittest.main()
