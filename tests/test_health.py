import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from backend.routes.health import MORNINGS, VN_TZ, _check_ingestion, _check_session, _screener_max_age, _weekday_job_max_age


def vn(day, hour, minute=0):
    # 2026-12-21 is a Monday.
    return datetime(2026, 12, day, hour, minute, tzinfo=VN_TZ)


class WeekdayJobAgeTest(unittest.TestCase):
    def is_fresh(self, finished, now):
        age = (now - finished).total_seconds() / 60
        return age <= _weekday_job_max_age(16, 5, 180, now)

    def test_night_and_weekend_are_fresh(self):
        self.assertTrue(self.is_fresh(vn(23, 16, 38), vn(24, 0, 36)))
        self.assertTrue(self.is_fresh(vn(25, 16, 38), vn(27, 12)))
        self.assertTrue(self.is_fresh(vn(25, 16, 38), vn(28, 19)))

    def test_missed_run_is_stale_after_grace(self):
        self.assertTrue(self.is_fresh(vn(22, 16, 38), vn(23, 19)))
        self.assertFalse(self.is_fresh(vn(22, 16, 38), vn(23, 19, 5)))
        self.assertFalse(self.is_fresh(vn(24, 16, 38), vn(27, 12)))


class MorningJobTest(unittest.TestCase):
    def test_runs_tuesday_to_saturday(self):
        # Saturday's run is still the latest one on Monday; Tuesday's is due at 07:25.
        self.assertEqual(_weekday_job_max_age(6, 25, 60, vn(28, 12), MORNINGS), 2 * 1440 + 335 + 1)
        self.assertEqual(_weekday_job_max_age(6, 25, 60, vn(22, 7, 25), MORNINGS), 61)

    def test_missing_session_is_reported(self):
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder) / "x.sqlite"
            with sqlite3.connect(db) as conn:
                conn.execute("CREATE TABLE foreign_volume_minute (trading_date TEXT)")
                conn.executemany("INSERT INTO foreign_volume_minute VALUES (?)", [("2026-12-23",), ("2026-12-24",), ("2026-12-25",)])
                conn.execute("CREATE TABLE p (d TEXT)")
                conn.execute("INSERT INTO p VALUES ('2026-12-23')")
            conn.close()

            def status(now):
                return _check_session(db, "SELECT MAX(d) FROM p", db, now)["status"]
            self.assertEqual(status(vn(25, 7)), "ok")  # Not published and loaded yet.
            self.assertEqual(status(vn(25, 8)), "warn")


class ScreenerAgeTest(unittest.TestCase):
    def test_session_and_off_hours(self):
        self.assertEqual(_screener_max_age(vn(23, 9, 10)), 40)
        self.assertEqual(_screener_max_age(vn(23, 15, 59)), 40)
        # Before the first run is due, yesterday's 15:30 run is the latest one.
        self.assertEqual(_screener_max_age(vn(23, 9, 0)), 17 * 60 + 31)
        self.assertEqual(_screener_max_age(vn(27, 15, 30)), 48 * 60 + 1)


class IngestionScopeTest(unittest.TestCase):
    def check(self, **meta):
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder) / "x.sqlite"
            finished = datetime.now(timezone.utc) - timedelta(hours=1)
            values = {"last_run_at": finished.isoformat(), "last_run_failed": "0", "last_run_status": "ok", **meta}
            conn = sqlite3.connect(db)
            conn.execute("CREATE TABLE meta (k TEXT PRIMARY KEY, v TEXT)")
            conn.executemany("INSERT INTO meta VALUES (?, ?)", values.items())
            conn.commit()
            conn.close()
            return _check_ingestion(db, finished_key="last_run_at", max_age_minutes=120)["status"]

    def test_completed_resume_is_ok(self):
        self.assertEqual(self.check(last_run_scope="resume"), "ok")

    def test_real_problems_still_warn(self):
        self.assertEqual(self.check(last_run_scope="subset"), "warn")
        self.assertEqual(self.check(last_run_scope="resume", last_run_failed="3"), "warn")
        self.assertEqual(self.check(last_run_scope="resume", last_run_status="partial"), "warn")


if __name__ == "__main__":
    unittest.main()
