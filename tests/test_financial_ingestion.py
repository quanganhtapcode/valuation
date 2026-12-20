import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.fetch import vci_financials as fetch
from scripts.fetch import vci_financials_api as api


class IngestionTests(unittest.TestCase):
    def test_pending_probe_and_resume_preserve_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "temp.sqlite"
            conn = sqlite3.connect(db)
            fetch.ensure_schema(conn)
            conn.execute("INSERT INTO fetch_log VALUES ('FPT','ok','','2026-01-01')")
            conn.commit()
            snapshot = Path(tmp) / "symbols.json"
            snapshot.write_text("previous")
            argv = ["fetch", "--db-path", str(db), "--out-dir", tmp, "--symbols", "FPT",
                    "--symbols-file", str(snapshot), "--resume-missing"]
            with (patch.object(fetch, "archive_notes") as archive,
                  patch.object(api, "request_json") as http,
                  patch.object(api, "REQUEST_DEADLINE", None)):
                with patch("sys.argv", argv + ["--check-pending"]):
                    self.assertEqual(fetch.main(), 3)
                    conn.execute("INSERT INTO fetch_log VALUES ('FPT','error','','2026-01-02')")
                    conn.commit()
                    self.assertEqual(fetch.main(), 0)
                conn.execute("DELETE FROM fetch_log WHERE status='error'")
                conn.commit()
                with patch("sys.argv", argv):
                    self.assertEqual(fetch.main(), 0)
                archive.assert_not_called()
                http.assert_not_called()
                self.assertEqual(snapshot.read_text(), "previous")
            conn.close()

    def test_rate_limit_includes_queue_time(self):
        with (patch.object(api, "_next_start", 12),
              patch.object(api, "REQUEST_DEADLINE", 11),
              patch.object(api.time, "monotonic", return_value=10)):
            with self.assertRaises(TimeoutError):
                api.reserve_request(20)
