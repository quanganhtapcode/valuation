import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.fetch import vci_technical as job


def body(frame=job.FRAME):
    return {"successful": True, "status": 200, "data": {"timeFrame": frame, "movingAverages": [{"name": "sma20"}]}}


class TechnicalFetchTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.db = str(Path(folder.name) / "technical.sqlite")
        self.answers = {"AAA": body(), "BBB": {"successful": True, "data": None}, "CCC": OSError("down")}
        self.asked = []
        self.enterContext(patch.object(job.api, "request_json", self.answer))

    def answer(self, _session, url):
        symbol = url.split("/")[-3]
        self.asked.append(symbol)
        found = self.answers[symbol]
        if isinstance(found, Exception):
            raise found
        return found

    def stored(self):
        with sqlite3.connect(self.db) as conn:
            return [row[0] for row in conn.execute("SELECT ticker FROM technical_snapshots ORDER BY 1")]

    def test_partial_run_keeps_rows_and_the_retry_asks_only_for_the_rest(self):
        self.assertEqual(job.run(self.db, ["AAA", "CCC"], 1), job.PARTIAL)
        self.assertEqual(self.stored(), ["AAA"])
        self.answers["CCC"] = body()
        self.asked.clear()
        self.assertEqual(job.run(self.db, ["AAA", "CCC"], 1), 0)
        self.assertEqual((self.asked, self.stored()), (["CCC"], ["AAA", "CCC"]))

    def test_missing_indicators_are_not_errors_but_a_dead_source_is(self):
        self.assertEqual(job.run(self.db, ["AAA", "BBB"], 1), 0)
        self.assertEqual(self.stored(), ["AAA"])
        Path(self.db).unlink()
        self.assertEqual(job.run(self.db, ["CCC"], 1), 1)

    def test_another_timeframe_is_refused(self):
        self.answers["AAA"] = body("ONE_WEEK")
        self.assertEqual(job.run(self.db, ["AAA"], 1), 1)
        self.assertEqual(self.stored(), [])
