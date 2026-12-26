import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from flask import Flask, jsonify

from backend.services import export_log


class ExportLogTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        patcher = patch.object(export_log, "LOG_FILE", Path(folder.name) / "log.sqlite")
        patcher.start()
        self.addCleanup(patcher.stop)
        app = Flask(__name__)
        self.job = {"state": "building"}

        def export_job():
            return jsonify(self.job)

        def api_stock_excel_url(symbol):
            return jsonify({"success": True, "url": "https://r2/x"})

        app.add_url_rule("/jobs", view_func=export_job)
        app.add_url_rule("/alias/<symbol>", endpoint="canonical_api_1", view_func=api_stock_excel_url)
        app.add_url_rule("/other", view_func=lambda: "ok", endpoint="other")
        app.after_request(export_log.record)
        self.client = app.test_client()

    def rows(self):
        if not export_log.LOG_FILE.exists():
            return []
        connection = sqlite3.connect(export_log.LOG_FILE)
        try:
            return connection.execute("SELECT ip, kind, items, format, years, file, size FROM exports").fetchall()
        finally:
            connection.close()

    def test_only_a_finished_job_is_logged(self):
        url = "/jobs?kind=financials&tickers=FPT,VCB&format=xlsx&from_year=2017&to_year=2025"
        visitor = {"CF-Connecting-IP": "1.2.3.4", "X-Forwarded-For": "9.9.9.9, 1.2.3.4"}
        self.client.get(url, headers=visitor)
        self.client.get("/other")
        self.assertEqual(self.rows(), [])
        self.job = {"state": "ready", "url": "/api/exports/files/x", "name": "a.zip", "size": 5}
        self.client.get(url, headers=visitor)
        self.assertEqual(self.rows(), [("1.2.3.4", "financials", "FPT,VCB", "xlsx", "2017-2025", "a.zip", 5)])

    def test_alias_and_visitor_behind_the_website_proxy(self):
        self.client.get("/alias/fpt", headers={
            "User-Agent": "Next.js API Proxy", "CF-Connecting-IP": "13.0.0.1", "X-Forwarded-For": "5.6.7.8, 13.0.0.1"})
        self.assertEqual(self.rows(), [("5.6.7.8", "vietcap", "FPT", "xlsx", "", "FPT.xlsx", None)])

    def test_a_logging_failure_does_not_break_the_download(self):
        with patch.object(export_log, "_connect", side_effect=sqlite3.OperationalError("locked")), self.assertLogs(level="ERROR"):
            self.assertEqual(self.client.get("/alias/FPT").status_code, 200)


if __name__ == "__main__":
    unittest.main()
