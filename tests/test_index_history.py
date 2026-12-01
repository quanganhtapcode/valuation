import sqlite3
import tempfile
import unittest
from pathlib import Path

from backend.routes.handlers.index_history import read_index_history


class IndexHistoryTests(unittest.TestCase):
    def test_compact_pages_match_full_rows_for_unified_and_legacy_databases(self):
        for unified in (True, False):
            with self.subTest(unified=unified), tempfile.TemporaryDirectory() as directory:
                db_path = str(Path(directory) / "history.sqlite")
                columns = "symbol TEXT, totalVolume INTEGER, " if unified else ""
                with sqlite3.connect(db_path) as conn:
                    conn.execute(
                        f"CREATE TABLE market_index_history ({columns}"
                        "tradingDate TEXT, closeIndex REAL, totalMatchVolume INTEGER)"
                    )
                    for day in range(1, 5):
                        head = ("HNXIndex", day if day % 2 else 0) if unified else ()
                        values = (*head, f"2026-10-0{day}", 100 + day, 10 * day)
                        placeholders = ",".join("?" for _ in values)
                        conn.execute(f"INSERT INTO market_index_history VALUES ({placeholders})", values)
                    if unified:
                        conn.execute("INSERT INTO market_index_history VALUES ('VN30',1,'2026-10-04',20,30)")

                args = dict(db_path=db_path, index="HNXINDEX")
                full = read_index_history(**args, days=-1)
                expected = [
                    dict(tradingDate=row["tradingDate"], closeIndex=row["closeIndex"],
                         totalVolume=row.get("totalVolume") or row["totalMatchVolume"])
                    for row in full
                ]
                first = read_index_history(**args, days=2, compact=True)
                older = read_index_history(**args, days=2, before=first[-1]["tradingDate"], compact=True)
                self.assertEqual(len(first), 2)
                self.assertEqual(len(older), 2)
                self.assertEqual(first + older, expected)
                self.assertFalse(read_index_history(**args, days=2, before=older[-1]["tradingDate"], compact=True))
