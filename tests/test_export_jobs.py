import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from flask import Flask

from backend.routes import downloads, market_exports
from backend.services import export_jobs as jobs


class ExportJobTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for name, value in {"EXPORT_DIR": Path(folder.name), "_upload": lambda *_: None}.items():
            patcher = patch.object(jobs, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        app = Flask(__name__)
        app.register_blueprint(downloads.download_bp)
        app.register_blueprint(market_exports.market_exports_bp)
        self.client = app.test_client()
        downloads.download_tracker.clear()

    def launch(self, command, **_):
        """Stand in for the separate process: build at once, in this one."""
        with patch.object(jobs, "_lock", return_value=jobs.os.open(jobs.EXPORT_DIR / "x", jobs.os.O_CREAT)), patch.object(jobs.os, "nice"):
            jobs.run(command[-1])

    def test_same_request_shares_one_file(self):
        first = jobs.job_key("financials", "format=csv&tickers=FPT&schema=2")
        self.assertEqual(first, jobs.job_key("financials", "tickers=FPT&format=csv&kind=financials"))
        self.assertNotEqual(first, jobs.job_key("financials", "format=xlsx&tickers=FPT"))

    def test_job_runs_once_then_serves_the_file(self):
        def view():
            return downloads.send_file(jobs.ROOT / "requirements.txt", as_attachment=True, download_name="a.zip")

        url = "/api/exports/jobs?kind=financials&format=csv&scope=ticker&tickers=FPT,VCB&from_year=2024&to_year=2025"
        with patch.object(jobs, "_view", return_value=view), patch.object(jobs.subprocess, "Popen", side_effect=self.launch) as popen:
            self.client.get(url)
            job = self.client.get(url).get_json()
            self.assertEqual((job["state"], job["name"]), ("ready", "financials-FPT-VCB-csv_2024-2025.zip"))
            self.assertEqual(popen.call_count, 1)
        with self.client.get(job["url"]) as response:
            self.assertEqual(response.data, (jobs.ROOT / "requirements.txt").read_bytes())
        self.assertEqual(sum(map(len, downloads.download_tracker.values())), 1)

    def test_failure_is_reported_and_unknown_files_are_refused(self):
        with patch.object(jobs.subprocess, "Popen", side_effect=self.launch):
            url = "/api/exports/jobs?kind=market&dataset=nope"
            self.client.get(url)
            self.assertEqual(self.client.get(url).status_code, 400)
        self.assertEqual(self.client.get("/api/exports/files/" + "a" * 32).status_code, 404)
        self.assertEqual(self.client.get("/api/exports/jobs?kind=x").status_code, 400)

    def test_queue_is_limited_and_old_files_are_removed(self):
        with patch.object(jobs, "MAX_WAITING", 0):
            self.assertEqual(self.client.get("/api/exports/jobs?kind=archive").status_code, 503)
        old = jobs.EXPORT_DIR / "old"
        old.mkdir()
        jobs._write(old / "result.json", {"state": "ready"})
        jobs.os.utime(old / "result.json", (0, time.time() - jobs.KEEP_SECONDS - 5))
        jobs.sweep()
        self.assertFalse(old.exists())


if __name__ == "__main__":
    unittest.main()
