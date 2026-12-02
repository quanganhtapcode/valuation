import json
import sqlite3
import unittest
from contextlib import closing
from datetime import date, timedelta

from scripts.fetchers.generate_ai_analysis import company_mentioned, company_news_quarter, fetch_disclosures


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

    def test_disclosures_match_issuer_name_ticker_and_publication_date(self):
        today = date.today()
        with closing(sqlite3.connect(":memory:")) as conn:
            conn.execute("CREATE TABLE items(id INTEGER PRIMARY KEY, symbol, tab, public_date, raw_json)")
            for name, ticker, age, title in [
                ("Vinaceglass", "CGV", 4, "Đại hội đồng cổ đông"),
                ("Vinaceglass", "CGV", 4, "Đại hội đồng cổ đông"),
                ("CGV Cinema", "CGV", 1, "Doanh thu phim"),
                ("Vinaceglass", "XYZ", 2, "Sai mã"),
                ("Vinaceglass", "CGV", -2, "Chưa công bố"),
                ("Vinaceglass", "CGV", 400, "Tin cũ"),
            ]:
                raw = json.dumps({"organNameVi": name, "ticker": ticker, "eventTitleVi": title})
                conn.execute("INSERT INTO items VALUES(NULL, 'CGV', 'agm', ?, ?)", (str(today - timedelta(days=age)), raw))
            result = fetch_disclosures(conn, "CGV", ("Vinaceglass",))
        self.assertEqual([item["title"] for item in result], ["Đại hội đồng cổ đông"])
