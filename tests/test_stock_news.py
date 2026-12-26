import json
import sqlite3
import unittest
from datetime import date
from unittest.mock import patch

from backend.services.ai_providers import generate
from backend.services.stock_news import financial_snapshot, parse_thesis, refresh_needed
from scripts.ai_analysis import save_analysis


class StockNewsTests(unittest.TestCase):
    def setUp(self):
        self.items = [dict(id=0, date="2026-12-20", title="FPT công bố cổ tức",
                           url="javascript:alert(1)", source="Vietcap")]
        self.payload = dict(summary="FPT công bố kế hoạch trả cổ tức.", summary_news_ids=[0],
                            overall_sentiment="mixed", bull_case=[], bear_case=[],
                            watch_out="Đối chiếu thời điểm chốt quyền.")

    def test_citations_and_fields(self):
        self.payload["sources"] = [{"title": "fake"}]
        result = parse_thesis(json.dumps(self.payload), self.items, {})
        self.assertEqual(result["sources"][0]["title"], self.items[0]["title"])
        self.assertNotIn("url", result["sources"][0])
        for invalid in (dict(summary_news_ids=[9]), dict(bull_case=["invalid"]),
                        dict(overall_sentiment="bullish"), dict(summary="Khuyến nghị mua cổ phiếu.")):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                parse_thesis(json.dumps(self.payload | invalid), self.items, {})

    def test_keep_valuation_and_reject_invalid_replacement(self):
        with sqlite3.connect(":memory:") as db:
            db.execute("""CREATE TABLE ai_financial_analysis(ticker,year_report,quarter_report,
                analysis_vi,analysis_json,news_json,model,generated_at,
                PRIMARY KEY(ticker,year_report,quarter_report))""")
            db.execute("INSERT INTO ai_financial_analysis VALUES('FPT',2026,3,'','keep','old','','')")
            with self.assertRaises(ValueError):
                save_analysis(db, "FPT", 2026, 3, "{}", "test", self.items, {})
            self.assertEqual(db.execute("SELECT news_json FROM ai_financial_analysis").fetchone()[0], "old")
            save_analysis(db, "FPT", 2026, 3, json.dumps(self.payload), "test", self.items, {})
            self.assertEqual(db.execute("SELECT analysis_json FROM ai_financial_analysis").fetchone()[0], "keep")

    def test_same_day_material_news_once(self):
        today = date(2026, 12, 20)
        self.assertTrue(refresh_needed({}, self.items, today.isoformat(), today))
        self.assertFalse(refresh_needed({"sources": self.items}, self.items, today.isoformat(), today))

    def test_missing_prior_and_bank_revenue(self):
        year = date.today().year
        with sqlite3.connect(":memory:") as db:
            db.execute("CREATE TABLE income_statement(ticker,period_kind,year_report,quarter_report,isa3,isa20)")
            db.execute("CREATE TABLE cash_flow(ticker,period_kind,year_report,quarter_report,cfa18)")
            db.execute("INSERT INTO income_statement VALUES('VCB','QUARTER',?,1,0,5000000000)", (year,))
            self.assertEqual(financial_snapshot(db, "VCB", year, 1), {"period": f"Q1.{year}", "profit": 5})

    def test_provider_fallback(self):
        with patch("backend.services.ai_providers._PROVIDER_ORDER", ["groq"]), \
             patch("backend.services.ai_providers._provider_models", return_value=["other"]), \
             patch("backend.services.ai_providers._call_provider_model",
                   side_effect=[RuntimeError("offline"), "valid"]):
            self.assertEqual(generate("test", groq_models=("primary", "backup")), ("valid", "groq:backup"))
