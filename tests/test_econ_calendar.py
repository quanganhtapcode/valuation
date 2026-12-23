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
            conn.close()
            with patch.dict(os.environ, {"ECON_CALENDAR_DB_PATH": path}):
                rows = client.get("/events/economic?fromDate=20270101&toDate=20270131").json
                self.assertEqual([(r["kind"], r["importance"]) for r in rows], [("us_fomc", "high")])
                self.assertEqual(client.get("/events/economic?fromDate=20270201&toDate=20270101").status_code, 400)
            with patch.dict(os.environ, {"ECON_CALENDAR_DB_PATH": os.path.join(folder, "missing.sqlite")}):
                self.assertEqual(client.get("/events/economic").status_code, 503)


if __name__ == "__main__":
    unittest.main()
