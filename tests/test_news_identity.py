import unittest

from scripts.fetchers.generate_ai_analysis import company_mentioned, company_news_quarter


class NewsIdentityTests(unittest.TestCase):
    def test_ticker_tag_alone_cannot_identify_the_issuer(self):
        self.assertFalse(company_mentioned('CGV', ('Vinaceglass JSC',), 'CGV: CGV cinema', 'Movie revenue'))
        self.assertFalse(company_mentioned('CFM', ('CFM Private Equity',), 'CFM: Engine order', 'CFM International'))
        self.assertTrue(company_mentioned('X26', ('Công ty Cổ phần 26',), 'X26: Thông báo của Công ty Cổ phần 26', ''))
        self.assertTrue(company_mentioned('BBH', (), 'BBH: Tin doanh nghiệp', 'UPCoM: BBH'))
        self.assertFalse(company_mentioned('BBH', (), 'BBH: Tin doanh nghiệp', 'UPCoM: BBHA'))

    def test_news_only_period_uses_dated_evidence(self):
        self.assertEqual(company_news_quarter([{'date': ''}, {'date': '2026-12-01'}]), (2026, 4))
        self.assertIsNone(company_news_quarter([]))
