import datetime as dt
import json
import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from flask import Blueprint, Flask

from backend.routes.market.events import register
from scripts.fetch import econ_calendar as cal
from scripts.fetch import econ_figures as fig


def ics(*events):
    return "".join(f"BEGIN:VEVENT\r\nDTSTART{start}\r\nSUMMARY:{title}\r\nEND:VEVENT\r\n" for start, title in events)


class EconCalendarTest(unittest.TestCase):
    def test_nso_dates_and_periods(self):
        items = [{"title": "Tổng sản phẩm trong nước (GDP) quý IV và năm 2026", "date": "2027-01-03"},
                 {"title": "Tổng sản phẩm trong nước (GDP)", "date": "2027-01-03"},
                 {"title": "Chỉ số giá tiêu dùng (CPI), chỉ số giá vàng tháng 02 và 2 tháng đầu năm 2027", "date": "2027-3--03"},
                 {"title": "Chỉ số giá tiêu dùng (CPI) 2027", "date": "Tháng 12-2027"}]
        self.assertEqual(cal.parse_nso(f"var events={json.dumps(items)};"),
                         [("vn_gdp", "2027-01-03", None, "2026-Q4"), ("vn_cpi", "2027-03-03", None, "2027-02")])

    def test_bea_folded_title(self):
        text = ics((";VALUE=DATE-TIME:20261223T133000Z", "GDP (Third Estimate)\\, Industries\\, \r\n 3rd Quarter 2026"),
                   (":20270825T123000Z", "Personal Income and Outlays\\, July 2027"))
        self.assertEqual([(r.kind, r.period) for r in cal.parse_bea(text)],
                         [("us_gdp_third", "2026-Q3"), ("us_pce", "2027-07")])

    def test_bls_calendar_overrides_the_2027_schedule(self):
        releases = cal.parse_bls(ics((";TZID=US-Eastern:20270120T083000", "Consumer Price Index")))
        cpi = [r for r in releases if r.kind == "us_cpi"]
        self.assertEqual(len(cpi), 12)
        self.assertEqual(cpi[0], ("us_cpi", "2027-01-20", "2027-01-20T13:30:00Z", "2026-12"))
        # Daylight saving time moves the Vietnam release from 20:30 to 19:30.
        self.assertIn("2027-04-13T12:30:00Z", [r.starts_at for r in cpi])

    def test_fed_decision_is_next_day_in_vietnam(self):
        row = '<div class="fomc-meeting__month x"><strong>{}</strong></div><div class="fomc-meeting__date y">{}</div>'
        text = "2027 FOMC Meetings" + row.format("January", "26-27") + row.format("Apr/May", "30-1*")
        self.assertEqual([r.date for r in cal.parse_fed(text)], ["2027-01-28", "2027-05-02"])

    def test_store_replaces_upcoming_and_rejects_empty(self):
        conn = sqlite3.connect(":memory:")
        cal.ensure_schema(conn)
        today = dt.date(2027, 1, 10)
        old = [cal.Release("us_cpi", "2027-01-05", None, None), cal.Release("us_cpi", "2027-01-13", None, None)]
        cal.store(conn, "bls", old, today)
        cal.store(conn, "bls", [cal.Release("us_cpi", "2027-01-20", None, None)], today)
        with self.assertRaises(ValueError):
            cal.store(conn, "bls", [], today)
        self.assertEqual([r[0] for r in conn.execute("SELECT date FROM releases ORDER BY date")], ["2027-01-05", "2027-01-20"])

    def test_us_figures_match_the_release_by_vietnam_date(self):
        def event(title, actual, reference="2026-11-30"):
            return {"country": "US", "title": title, "date": "2026-12-09T19:00:00.000Z", "referenceDate": reference,
                    "actual": actual, "forecast": None, "previous": 4}
        figures = fig.parse_events([event("Interest Rate", 4.25), event("Interest Rate", 3.0, "2026-10-31"), event("Other", 1)])
        self.assertEqual(figures, {("us_fomc", "2026-12-10"): [("rate", 4.25, None, 4, "%")]})

    def test_other_countries_bring_their_own_dates(self):
        def event(country, title, actual, reference):
            return {"country": country, "title": title, "date": "2026-12-15T23:50:00.000Z", "referenceDate": reference, "actual": actual}
        events = [event("CN", "GDP Growth Rate YoY", 4.5, "2026-09-30"), event("CN", "NBS Manufacturing PMI", 49.4, "2026-11-30"),
                  event("GB", "Interest Rate", 4.0, "2026-12-31"), event("FR", "Interest Rate", 1.0, "2026-12-31")]
        self.assertEqual({(r.kind, r.date, r.period) for r in fig.parse_releases(events)},
                         {("cn_gdp", "2026-12-16", "2026-Q3"), ("cn_pmi", "2026-12-16", "2026-11"), ("gb_rate", "2026-12-16", None)})
        self.assertEqual(fig.parse_events(events)["cn_pmi", "2026-12-16"], [("manufacturing", 49.4, None, None, "")])

    def test_nso_monthly_report(self):
        report = """<p>Chỉ số sản xuất công nghiệp (IIP) tháng Mười ước tăng 2,3% so với tháng trước và tăng 15,0% so với cùng kỳ năm trước.
            Tính chung mười tháng năm 2026, IIP tăng 12,4% so với cùng kỳ năm trước.</p>
            <p>Tổng mức bán lẻ hàng hóa và doanh thu dịch vụ tiêu dùng theo giá hiện hành tháng Mười ước đạt 695,5 nghìn tỷ đồng, tăng 14,7% so với cùng kỳ năm trước.</p>
            <p>cán cân thương mại hàng hóa tháng Mười nhập siêu 1.007,31 tỷ USD. Chỉ số giá tiêu dùng (CPI) tháng Mười giảm 0,20% so với tháng trước;
            tăng 3,1% so với tháng 12/2025 và tăng 5,09% so với cùng kỳ năm 2025.</p>"""
        self.assertEqual(fig.parse_nso(report, 10), {"vn_cpi": {"mom": -0.2, "yoy": 5.09}, "vn_iip": {"yoy": 15.0},
                                                     "vn_retail": {"yoy": 14.7}, "vn_trade": {"balance": -1007.31}})
        # October must not be read from a November ("Mười Một") report.
        self.assertEqual(fig.parse_nso("(CPI) tháng Mười Một giảm 1,41% so với tháng trước", 10), {})

    def test_nso_quarterly_report(self):
        report = """Tổng sản phẩm trong nước (GDP) quý II/202 6 đạt mức khá, với tốc độ tăng ước đạt 8,39% so với cùng kỳ năm trước [1] . Trong đó,
            Chỉ số sản xuất công nghiệp (IIP) quý II/2026 ước tăng 11,2% so với cùng kỳ năm trước. (CPI) tháng 6/2026 tăng nhẹ 0,05% so với tháng trước"""
        self.assertEqual(fig.parse_nso(report, 6), {"vn_gdp": {"yoy": 8.39}, "vn_iip": {"quarter_yoy": 11.2}, "vn_cpi": {"mom": 0.05}})

    def test_results_are_pending_until_stored_and_never_erased(self):
        conn = sqlite3.connect(":memory:")
        cal.ensure_schema(conn)
        cal.store(conn, "bls", [cal.Release("us_cpi", "2027-01-13", "2027-01-13T13:30:00Z", None)], dt.date(2027, 1, 10))
        before, after = (dt.datetime(2027, 1, 13, hour, tzinfo=dt.timezone.utc) for hour in (13, 14))
        self.assertFalse(fig.is_pending(conn, before))
        fig.store(conn, "us_cpi", "2027-01-13", [fig.Figure("yoy", None, 3.6, 3.7, "%")])
        self.assertTrue(fig.is_pending(conn, after))
        fig.store(conn, "us_cpi", "2027-01-13", [fig.Figure("yoy", 3.5, 3.6, 3.7, "%")])
        fig.store(conn, "us_cpi", "2027-01-13", [fig.Figure("yoy", None, None, 3.7, "%"), fig.Figure("mom", None, 0.2, 0.1, "%")])
        self.assertTrue(fig.is_pending(conn, after), "one of two results is still missing")
        fig.store(conn, "us_cpi", "2027-01-13", [fig.Figure("yoy", None, None, 3.7, "%"), fig.Figure("mom", 0.3, 0.2, 0.1, "%")])
        self.assertFalse(fig.is_pending(conn, after))
        self.assertEqual(conn.execute("SELECT actual, forecast FROM figures").fetchall(), [(3.5, 3.6), (0.3, 0.2)])

    def test_api(self):
        app, bp = Flask(__name__), Blueprint("market", __name__)
        register(bp)
        app.register_blueprint(bp)
        client = app.test_client()
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "econ.sqlite")
            conn = sqlite3.connect(path)
            cal.ensure_schema(conn)
            cal.store(conn, "fed", [cal.Release("us_fomc", "2027-01-28", "2027-01-27T19:00:00Z", None)], dt.date(2027, 1, 1))
            fig.store(conn, "us_fomc", "2027-01-28", [fig.Figure("rate", 4.0, 4.25, 4.25, "%")])
            conn.close()
            with patch.dict(os.environ, {"ECON_CALENDAR_DB_PATH": path}):
                rows = client.get("/events/economic?fromDate=20270101&toDate=20270131").json
                self.assertEqual([(r["kind"], r["importance"]) for r in rows], [("us_fomc", "high")])
                self.assertEqual(rows[0]["figures"], [{"name": "rate", "actual": 4.0, "forecast": 4.25, "previous": 4.25, "unit": "%"}])
                self.assertEqual(client.get("/events/economic?fromDate=20270201&toDate=20270101").status_code, 400)
            with patch.dict(os.environ, {"ECON_CALENDAR_DB_PATH": os.path.join(folder, "missing.sqlite")}):
                self.assertEqual(client.get("/events/economic").status_code, 503)


if __name__ == "__main__":
    unittest.main()
