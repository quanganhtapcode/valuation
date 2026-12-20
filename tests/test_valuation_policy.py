import unittest
from unittest.mock import patch

from backend.services import beta
from backend.services.valuation_math import justified_forward_pe
from backend.services.valuation_policy import NO_CASHFLOW_MODELS, sector_archetype


class ArchetypeTests(unittest.TestCase):
    def test_level4_names(self):
        cases = {
            "Bảo hiểm nhân thọ": "insurance",
            "Quỹ đầu tư": "financial",
            "Môi giới chứng khoán": "securities",
            "Thiết bị điện": "general",
            "Đồ uống & giải khát": "general",
            "Sản xuất và Khai thác dầu khí": "cyclical",
            "Vật liệu xây dựng & Nội thất": "cyclical",
            "Sản xuất & Phân phối Điện": "utility",
            "Phần mềm": "general",
        }
        for name, expected in cases.items():
            self.assertEqual(sector_archetype(name), expected, name)

    def test_level2_fallback_and_bank_flag(self):
        self.assertEqual(sector_archetype("Phần mềm", "Công nghệ Thông tin"), "technology")
        self.assertEqual(sector_archetype("Unknown", "Bảo hiểm"), "insurance")
        self.assertEqual(sector_archetype("Thực phẩm", is_bank=True), "bank")
        self.assertEqual(sector_archetype("Life Insurance"), "insurance")
        self.assertIn("insurance", NO_CASHFLOW_MODELS)


class JustifiedPeTests(unittest.TestCase):
    def test_single_stage_matches_gordon(self):
        # With equal growth in both stages, P/E on next-year EPS = payout / (ke - g).
        pe = justified_forward_pe(roe=0.20, cost_of_equity=0.12, high_growth=0.04,
                                  stable_growth=0.04, years=5)
        self.assertAlmostEqual(pe, (1 - 0.04 / 0.20) / (0.12 - 0.04), places=9)

    def test_stays_finite_when_growth_near_ke(self):
        below = justified_forward_pe(0.28, 0.119, 0.122, 0.03, 5)
        above = justified_forward_pe(0.28, 0.124, 0.122, 0.03, 5)
        self.assertLess(below, 25)
        self.assertLess(abs(above - below), 2)

    def test_invalid_inputs(self):
        self.assertEqual(justified_forward_pe(0.0, 0.12, 0.1, 0.03, 5), 0.0)
        self.assertEqual(justified_forward_pe(0.2, 0.03, 0.1, 0.03, 5), 0.0)


class WaccTests(unittest.TestCase):
    def wacc(self, raw):
        result = {"beta": raw, "is_fallback": False, "index_used": "test"}
        with patch.object(beta, "calculate_beta", return_value=result):
            return beta.suggest_wacc("TEST")

    def test_low_beta_has_cost_of_equity_floor(self):
        out = self.wacc(0.2)
        self.assertEqual(out["beta"], beta.BETA_MIN)
        self.assertAlmostEqual(out["ke"], beta.RF_RATE + beta.BETA_MIN * beta.ERP, places=4)
        self.assertEqual(out["raw_beta"], 0.2)

    def test_blume_adjustment(self):
        self.assertAlmostEqual(self.wacc(1.5)["beta"], 0.67 * 1.5 + 0.33, places=3)
        self.assertEqual(self.wacc(4.0)["beta"], beta.BETA_MAX)


if __name__ == "__main__":
    unittest.main()
