from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from automation import macro_check
from backend.services.macro_series import ENDED, SERIES

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2027, 1, 1, 3, tzinfo=timezone.utc)


class MacroCheckTest(unittest.TestCase):
    def find(self, last: dict[str, str], fetched: dict[str, datetime]) -> dict[str, str]:
        db = sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.execute('CREATE TABLE macro_catalog (symbol, name_vi, last_date)')
        db.execute('CREATE TABLE macro_fetch_status (symbol, fetched_at)')
        db.executemany('INSERT INTO macro_catalog VALUES (?, ?, ?)', [(code, code, day) for code, day in last.items()])
        db.executemany('INSERT INTO macro_fetch_status VALUES (?, ?)', [(key, day.isoformat()) for key, day in fetched.items()])
        with patch.object(macro_check, 'SERIES', {code: SERIES[code] for code in last}):
            return macro_check.problems(db, NOW)

    def test_late_series_are_found_and_ended_ones_are_not(self):
        self.assertIn('FX_USDVND_SBV_BUY_D', ENDED)
        found = self.find({'VN_CPI_YOY_M': '2026-11-30', 'VN_ELEC_OUTPUT_M': '2026-09-30', 'VN_CREDIT_M': '2026-08-31',
                           'FX_USDVND_SBV_BUY_D': '2024-10-31'}, {'ECB:X': NOW})
        self.assertEqual(list(found), ['VN_ELEC_OUTPUT_M'])

    def test_silent_source_and_silent_job(self):
        symbol = SERIES['VN_CPI_YOY_M'].sources[0][0]
        last = {'VN_CPI_YOY_M': '2026-11-30'}
        self.assertEqual(list(self.find(last, {symbol: NOW - timedelta(days=20), 'ECB:X': NOW})), [f'source {symbol}'])
        self.assertEqual(list(self.find(last, {symbol: NOW - timedelta(days=2)})), ['job'])

    def test_each_problem_is_told_once_and_again_when_over(self):
        first = macro_check.message({'a': 'A late'}, {})
        self.assertIn('A late', first)
        self.assertEqual(macro_check.message({'a': 'A later still'}, {'a': 'A late'}), '')
        self.assertIn('✅', macro_check.message({}, {'a': 'A late'}))
        many = {str(key): 'x' * 200 for key in range(200)}
        self.assertLess(len(macro_check.message(many, {f'k{key}': 'y' * 200 for key in range(200)})), 4096)

    def test_sync_is_late_only_after_a_settled_source(self):
        with tempfile.TemporaryDirectory() as folder:
            source, market = Path(folder) / 's', Path(folder) / 'm'
            source.touch()
            db = sqlite3.connect(market)
            db.execute('CREATE TABLE inventory (dataset, copied_at_utc)')
            db.execute("INSERT INTO inventory VALUES ('macro_series', ?)", ((NOW - timedelta(hours=10)).isoformat(),))
            db.commit()
            db.close()
            for hours, late in ((11, False), (5, True), (1, False)):
                stamp = (NOW - timedelta(hours=hours)).timestamp()
                os.utime(source, (stamp, stamp))
                self.assertEqual(bool(macro_check.sync_problem(source, market, NOW)), late, hours)

    def test_failed_send_is_not_remembered(self):
        with tempfile.TemporaryDirectory() as folder, \
                patch.object(macro_check, 'STATE', Path(folder) / 'state.json'), \
                patch.object(macro_check, 'DB', Path(folder) / 'missing.sqlite'), \
                patch('sys.argv', ['macro_check']), \
                patch.object(macro_check, 'send', side_effect=subprocess.CalledProcessError(22, 'send')):
            with self.assertRaises(subprocess.CalledProcessError):
                macro_check.main()
            self.assertFalse(macro_check.STATE.exists())


class SafeRunAlertTest(unittest.TestCase):
    def run_job(self, command: str, mode: str) -> tuple[int, str]:
        with tempfile.TemporaryDirectory() as folder:
            sender, sent, db = Path(folder) / 'send.sh', Path(folder) / 'sent', Path(folder) / 'x.sqlite'
            sender.write_text(f'#!/bin/bash\necho "$2" >> {sent}\n')
            sender.chmod(0o755)
            sqlite3.connect(db).close()
            code = subprocess.run(
                ['bash', 'automation/safe_run.sh', '--name', 'test', '--db', db, '--command', command, '--retries', '0',
                 '--backup-dir', f'{folder}/b', '--notify-telegram', mode, '--notify-script', sender],
                cwd=ROOT, capture_output=True, timeout=60).returncode
            return code, sent.read_text() if sent.exists() else ''

    def test_only_runs_that_went_wrong_send(self):
        self.assertEqual(self.run_job('true', 'fail'), (0, ''))
        for command, code, status in (('exit 9', 1, '[FAILED]'), ('exit 75', 75, '[PARTIAL]')):
            result, text = self.run_job(command, 'fail')
            self.assertEqual(result, code)
            self.assertIn(status, text)
        self.assertIn('[OK]', self.run_job('true', '1')[1])
        self.assertEqual(self.run_job('exit 9', '0')[1], '')


if __name__ == '__main__':
    unittest.main()
