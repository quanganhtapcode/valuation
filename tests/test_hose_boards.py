import sqlite3
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from flask import Flask

from backend.routes.market_exports import DATASETS, export_market
from scripts.fetch.hose_boards import store_boards


class HoseBoardTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "company.sqlite"
        self.db = sqlite3.connect(self.path)
        self.addCleanup(self.db.close)
        self.db.executescript("""
            CREATE TABLE companies(ticker TEXT, organ_name TEXT, en_organ_name TEXT, icb_name3 TEXT);
            INSERT INTO companies VALUES ('FPT','FPT VN','FPT EN','Phần mềm');
        """)
        store_boards(self.db, {"PRIME": {"FPT", "VCB"}, "STANDARD": {"KSV"}}, "2026-12-31T00:00:00+00:00")

    def rows(self):
        return dict(self.db.execute("SELECT ticker, board FROM hose_boards"))

    def test_refresh_moves_shares_between_boards(self):
        store_boards(self.db, {"PRIME": {"FPT", "KSV"}, "STANDARD": {"VCB"}}, "2027-01-01T00:00:00+00:00")
        self.assertEqual(self.rows(), {"FPT": "PRIME", "KSV": "PRIME", "VCB": "STANDARD"})

    def test_bad_responses_keep_the_stored_list(self):
        before = self.rows()
        for prime, standard in ((set(), {"KSV"}), ({"FPT", "VCB"}, set()),
                                ({"FPT", "KSV"}, {"KSV"}), ({"FPT"}, {"KSV"})):
            with self.assertRaises(ValueError):
                store_boards(self.db, {"PRIME": prime, "STANDARD": standard}, "x")
            self.assertEqual(self.rows(), before)

    def test_export_lists_every_share_with_its_board(self):
        dataset = replace(DATASETS["hose-boards"], path=lambda: self.path)
        with patch.dict(DATASETS, {"hose-boards": dataset}), Flask(__name__).test_request_context(
                "/?dataset=hose-boards&layout=standard"):
            response = export_market()
            response.direct_passthrough = False
            lines = response.get_data(as_text=True).lstrip("\ufeff").splitlines()
        self.assertEqual(lines[0], "symbol,board,name,name_en,icb_name3,fetched_at_utc")
        self.assertEqual([line.split(",")[:2] for line in lines[1:]],
                         [["FPT", "PRIME"], ["KSV", "STANDARD"], ["VCB", "PRIME"]])


if __name__ == "__main__":
    unittest.main()
