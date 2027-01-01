import csv
import io
import json
import os
import shutil
import sqlite3
import tempfile
import threading
import time
import unittest
from contextlib import closing
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import pandas
from flask import Flask
from openpyxl import load_workbook

from backend.master import auth, jobs, password, sources, xlsx
from backend.routes.master import COOKIE, master_bp

PASSWORD = "mot mat khau du dai"
SITE = {"X-Forwarded-Host": "stock.test", "Origin": "https://stock.test", "X-Real-IP": "1.2.3.4"}
FOREVER = "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n) SELECT COUNT(*) FROM n"


class MasterCase(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder, ignore_errors=True)
        self.db = self.folder / "data.sqlite"
        with closing(sqlite3.connect(self.db)) as connection, connection:
            connection.execute("CREATE TABLE prices (symbol TEXT, day TEXT, close REAL, note)")
            connection.execute("CREATE INDEX by_symbol ON prices (symbol)")
            connection.executemany("INSERT INTO prices VALUES (?, ?, ?, ?)", [
                ("FPT", "2026-01-01", 100.5, "Đã Kiểm"), ("VCB", "2026-01-02", 90, "=1+1"),
                ("HPG", "2026-01-03", 9, None), ("FPT", "2026-01-04", 101, b"\x01\x02")])
        self.secret = self.folder / "secret.sqlite"
        with closing(sqlite3.connect(self.secret)) as connection, connection:
            connection.execute("CREATE TABLE hidden (x)")
        listed = {"test": ("", self.db)}
        for patcher in (patch.object(auth, "HOME", self.folder / "home"), patch.object(auth, "ENV_FILE", self.folder / ".env"),
                        patch.object(sources, "OTHERS", listed), patch.object(sources, "DATABASES", {})):
            patcher.start()
            self.addCleanup(patcher.stop)
        app = Flask(__name__)
        app.register_blueprint(master_bp)
        self.app = app
        self.client = app.test_client()
        self.csrf = ""

    def post(self, path, body=None, client=None, **headers):
        return (client or self.client).post(
            f"/api/master/{path}", json=body or {}, base_url="https://127.0.0.1:8000",
            headers={**SITE, "X-CSRF-Token": self.csrf, **{key.replace("_", "-"): value for key, value in headers.items()}})

    def get(self, path, client=None):
        return (client or self.client).get(f"/api/master/{path}", base_url="https://127.0.0.1:8000", headers=SITE)

    def sign_in(self):
        password.save(PASSWORD)
        response = self.post("login", {"password": PASSWORD})
        self.assertEqual(response.status_code, 200)
        self.csrf = response.json["csrf"]
        return response

    def sql(self, text, **more):
        return self.post("rows", {"db": "test", "sql": text, **more})


class SignInTests(MasterCase):
    def test_locked_until_a_password_is_set(self):
        self.assertEqual(self.get("session").json, {"configured": False, "signed_in": False})
        self.assertEqual(self.post("login", {"password": ""}).status_code, 503)

    def test_password_is_saved_as_a_hash_next_to_other_settings(self):
        auth.ENV_FILE.write_text("KEY=value\n")
        password.save("first password here")
        password.save(PASSWORD)
        text = auth.ENV_FILE.read_text()
        self.assertTrue(text.startswith("KEY=value\n"))
        self.assertEqual(text.count(auth.ENV_NAME), 1)
        self.assertNotIn(PASSWORD, text)
        self.assertEqual(auth.ENV_FILE.stat().st_mode & 0o777, 0o600)

    def test_cookie_and_sign_out(self):
        cookie = self.sign_in().headers["Set-Cookie"]
        for part in (f"{COOKIE}=", "HttpOnly", "Secure", "SameSite=Strict", "Path=/"):
            self.assertIn(part, cookie)
        self.assertNotIn("Domain", cookie)
        token = self.client.get_cookie(COOKIE, domain="127.0.0.1").value
        self.assertNotIn(token.encode(), (auth.HOME / "auth.sqlite").read_bytes())
        response = self.get("sources")
        self.assertEqual(response.status_code, 200)
        for name in ("Cache-Control", "CDN-Cache-Control", "Cloudflare-CDN-Cache-Control"):
            self.assertIn("no-store", response.headers[name])
        self.assertIn("noindex", response.headers["X-Robots-Tag"])
        self.assertEqual(self.post("logout").status_code, 200)
        self.client.set_cookie(COOKIE, token, domain="127.0.0.1", secure=True)
        self.assertEqual(self.get("sources").status_code, 401)

    def test_session_ends_with_time_and_with_a_new_password(self):
        self.sign_in()
        with patch.object(auth.time, "time", return_value=time.time() + auth.SESSION_SECONDS + 1):
            self.assertEqual(self.get("sources").status_code, 401)
        self.assertEqual(self.get("sources").status_code, 200)
        password.save("another long password")
        self.assertEqual(self.get("sources").status_code, 401)

    def test_guessing_is_blocked_per_visitor(self):
        password.save(PASSWORD)
        with self.assertLogs("backend.routes.master", "WARNING") as logs:
            for _ in range(auth.TRIES):
                self.assertEqual(self.post("login", {"password": "wrong-guess"}).status_code, 401)
            blocked = self.post("login", {"password": PASSWORD})
        self.assertEqual(blocked.status_code, 429)
        self.assertGreater(blocked.json["error"]["seconds"], 0)
        self.assertNotIn("wrong-guess", "".join(logs.output))
        self.assertEqual(self.post("login", {"password": PASSWORD}, X_Real_IP="5.6.7.8").status_code, 200)

    def test_guessing_is_blocked_across_visitors(self):
        password.save(PASSWORD)
        with patch.object(auth, "ALL_TRIES", 3), self.assertLogs("backend.routes.master", "WARNING"):
            codes = [self.post("login", {"password": "x"}, X_Real_IP=f"9.9.9.{n}").status_code for n in range(4)]
        self.assertEqual(codes, [401, 401, 401, 429])

    def test_every_other_route_needs_a_session(self):
        password.save(PASSWORD)
        checked = 0
        for rule in self.app.url_map.iter_rules():
            if not rule.rule.startswith("/api/master/") or rule.endpoint in {"master.session", "master.login"}:
                continue
            path = rule.rule.removeprefix("/api/master/").replace("<job_id>", "0" * 32)
            for method in rule.methods - {"HEAD", "OPTIONS"}:
                response = self.get(path) if method == "GET" else self.post(path)
                self.assertEqual(response.status_code, 401, rule.rule)
                checked += 1
        self.assertEqual(checked, 10)

    def test_other_sites_and_hosts_are_refused(self):
        self.sign_in()
        self.assertEqual(self.sql("SELECT 1", ).status_code, 200)
        body = {"db": "test", "sql": "SELECT 1"}
        self.assertEqual(self.post("rows", body, Origin="https://pdf.test").status_code, 403)
        self.assertEqual(self.post("rows", body, Origin="").status_code, 403)
        self.assertEqual(self.post("rows", body, X_CSRF_Token="wrong").status_code, 403)
        self.assertEqual(self.post("login", {"password": PASSWORD}, Origin="https://pdf.test").status_code, 403)
        outside = self.client.get("/api/master/session", base_url="https://trading-api.quanganh.org")
        self.assertEqual(outside.status_code, 404)


class FileCase(MasterCase):
    def setUp(self):
        super().setUp()
        self.sign_in()

    def wait(self, job_id):
        for _ in range(300):
            status = next(item for item in self.get("files").json["files"] if item["id"] == job_id)
            if status["state"] in {"ready", "failed"}:
                return status
            time.sleep(0.1)
        self.fail("The file was never finished")

    def file(self, **body):
        response = self.post("files", {"db": "test", **body})
        self.assertEqual(response.status_code, 202)
        status = self.wait(response.json["id"])
        self.assertEqual(status["state"], "ready", status)
        download = self.get(f"files/{status['id']}/download")
        self.assertIn(status["name"], download.headers["Content-Disposition"])
        self.assertIn("no-store", download.headers["Cache-Control"])
        data = download.data
        download.close()
        return status, data


class DataTests(FileCase):
    def table(self, path="rows", **more):
        return self.post(path, {"db": "test", "table": "prices", **more})

    def test_browse_sort_filter_and_pages(self):
        self.assertEqual([item["id"] for item in self.get("sources").json["sources"]], ["test"])
        table = self.post("tables", {"db": "test"}).json["tables"][0]
        self.assertEqual((table["name"], [item["name"] for item in table["columns"]]),
                         ("prices", ["symbol", "day", "close", "note"]))
        page = self.table(sort="close", descending=True, limit=3).json
        self.assertEqual([row[2] for row in page["rows"]], [101, 100.5, 90])
        self.assertTrue(page["more"])
        last = self.table(sort="close", descending=True, limit=3, offset=3).json
        self.assertEqual(([row[2] for row in last["rows"]], last["more"]), ([9], False))

        def symbols(**item):
            return [row[0] for row in self.table(filters=[item], columns=["symbol"]).json["rows"]]
        self.assertEqual(symbols(column="note", operator="contains", value="đã kiểm"), ["FPT"])
        self.assertEqual(symbols(column="close", operator=">", value="95"), ["FPT", "FPT"])
        self.assertEqual(symbols(column="note", operator="empty"), ["HPG"])
        self.assertEqual(symbols(column="symbol", operator="=", value="' OR 1=1 --"), [])
        self.assertEqual(self.table("count", filters=[{"column": "symbol", "operator": "=", "value": "FPT"}]).json, {"count": 2})

    def test_unknown_names_are_refused(self):
        for body in ({"db": "secret", "sql": "SELECT 1"}, {"db": "../secret.sqlite", "sql": "SELECT 1"},
                     {"db": "test", "table": 'prices" --'}, {"db": "test", "table": "prices", "sort": "nope"},
                     {"db": "test", "table": "prices", "columns": ["1"]},
                     {"db": "test", "table": "prices", "filters": [{"column": "close", "operator": "; DROP"}]}):
            self.assertEqual(self.post("rows", body).status_code, 400, body)

    def test_sql_only_reads(self):
        before = self.db.read_bytes()
        self.assertEqual(self.sql("WITH a AS (SELECT 1 AS x) SELECT x, x FROM a; -- end").json["rows"], [[1, 1]])
        self.assertEqual(self.sql("PRAGMA table_info(prices)").status_code, 200)
        target = self.folder / "stolen.sqlite"
        for statement in (
            "INSERT INTO prices VALUES ('X', '', 1, '')", "UPDATE prices SET close = 0", "DELETE FROM prices",
            "DROP TABLE prices", "CREATE TABLE t (x)", "CREATE TEMP TABLE t (x)", "ALTER TABLE prices ADD COLUMN z",
            f"ATTACH '{self.secret}' AS other", f"VACUUM INTO '{target}'", "VACUUM", "REINDEX", "ANALYZE", "BEGIN",
            "SAVEPOINT a", "PRAGMA query_only=OFF", "PRAGMA journal_mode=WAL", "PRAGMA writable_schema=ON",
            "PRAGMA temp_store_directory='/tmp'", "SELECT load_extension('/tmp/x')", "EXPLAIN DELETE FROM prices",
            "WITH a AS (SELECT 1) DELETE FROM prices",
            f"CREATE VIRTUAL TABLE temp.v USING fts5(x, content='{self.secret}')",
        ):
            response = self.sql(statement)
            self.assertEqual(response.status_code, 400, statement)
            self.assertEqual(response.json["error"]["code"], "READ_ONLY", statement)
        for statement in ("SELECT 1; DELETE FROM prices", "SELECT nope", "-- nothing", "SELECT readfile('/etc/passwd')"):
            self.assertEqual(self.sql(statement).json["error"]["code"], "BAD_SQL", statement)
        self.assertFalse(target.exists())
        self.assertEqual(self.db.read_bytes(), before)

    def test_endless_and_huge_queries_are_stopped(self):
        with patch.object(jobs, "ROWS_SECONDS", 1):
            self.assertEqual(self.sql(FOREVER).json["error"]["code"], "TIMEOUT")
        job_id = "a" * 32
        other = self.app.test_client()
        other.set_cookie(COOKIE, self.client.get_cookie(COOKIE, domain="127.0.0.1").value, domain="127.0.0.1", secure=True)

        def stop():
            while not (auth.HOME / "rows" / job_id).is_dir():
                time.sleep(0.02)
            time.sleep(0.3)
            self.post(f"cancel/{job_id}", client=other)
        thread = threading.Thread(target=stop)
        thread.start()
        self.assertEqual(self.sql(FOREVER, id=job_id).json["error"]["code"], "CANCELLED")
        thread.join()
        self.assertEqual(self.sql("SELECT randomblob(2000000000)").status_code, 400)
        self.assertEqual(list((auth.HOME / "rows").iterdir()), [])

    def test_screen_values_survive_json(self):
        row = self.sql(f"SELECT {2 ** 60}, 9e999, x'0102', '{'a' * 3000}', NULL").json["rows"][0]
        self.assertEqual((row[0], row[1], row[2], row[4]), (str(2 ** 60), "inf", "<2 bytes>", None))
        self.assertEqual(len(row[3]), 2001)

    def test_a_long_read_does_not_block_a_data_updater(self):
        job = self.post("files", {"db": "test", "sql": FOREVER, "format": "csv"}).json
        time.sleep(0.7)
        with closing(sqlite3.connect(self.db, timeout=0.2)) as connection, connection:
            connection.execute("INSERT INTO prices VALUES ('NEW', '', 1, '')")
        self.post(f"cancel/{job['id']}")
        self.assertEqual(self.wait(job["id"])["error"], "CANCELLED")

    def test_files_hold_the_filtered_rows(self):
        wanted = {"table": "prices", "filters": [{"column": "close", "operator": ">=", "value": "90"}], "sort": "day"}
        status, data = self.file(format="csv", **wanted)
        self.assertTrue(data.startswith(b"\xef\xbb\xbf"))
        rows = list(csv.reader(io.StringIO(data.decode("utf-8-sig"))))
        self.assertEqual(rows, [["symbol", "day", "close", "note"], ["FPT", "2026-01-01", "100.5", "Đã Kiểm"],
                                ["VCB", "2026-01-02", "90.0", "'=1+1"], ["FPT", "2026-01-04", "101.0", "0102"]])
        self.assertEqual(status["rows"], 3)
        _, data = self.file(format="xlsx", **wanted)
        sheet = load_workbook(io.BytesIO(data)).active
        self.assertEqual(list(sheet.values)[2], ("VCB", "2026-01-02", 90, "=1+1"))
        self.assertEqual(sheet["D3"].data_type, "s" if sheet["D3"].data_type == "s" else "inlineStr")

    def test_more_rows_than_the_public_limit(self):
        status, data = self.file(format="csv", sql="WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n LIMIT 150000) SELECT i FROM n")
        self.assertEqual((status["rows"], data.count(b"\n")), (150_000, 150_001))

    def test_failed_and_removed_files(self):
        job = self.post("files", {"db": "test", "sql": "DELETE FROM prices", "format": "csv"}).json
        self.assertEqual(self.wait(job["id"])["error"], "READ_ONLY")
        self.assertEqual(self.get(f"files/{job['id']}/download").status_code, 404)
        self.assertEqual(self.post(f"files/{job['id']}/remove").json, {"files": []})

    def test_a_dead_worker_is_reported(self):
        folder = auth.HOME / "files" / ("b" * 32)
        folder.mkdir(parents=True)
        (folder / "status.json").write_text(json.dumps({"state": "building", "at": 1}))
        self.assertEqual(self.get("files").json["files"][0]["state"], "failed")


class DatasetTests(FileCase):
    """The Downloads page's datasets, without its limits."""

    def setUp(self):
        super().setUp()
        prices = self.folder / "prices.sqlite"
        days = [(date(2024, 1, 1) + timedelta(days=number)).isoformat() for number in range(1_050)]
        with closing(sqlite3.connect(prices)) as connection, connection:
            connection.execute("CREATE TABLE stock_price_history (symbol, time, open, high, low, close, volume)")
            connection.executemany("INSERT INTO stock_price_history VALUES (?, ?, 10, 12, 9, 11, 5000)",
                                   ((f"S{number:02}", day) for number in range(100) for day in days))
        patcher = patch.dict(os.environ, {"ADJUSTED_PRICES_DB_PATH": str(prices)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def dataset(self, **params):
        return self.file(export="market", params={"dataset": "adjusted-prices", "layout": "standard", **params})

    def test_every_symbol_and_year_in_one_file(self):
        header = ["symbol", "date", "open_vnd", "high_vnd", "low_vnd", "close_vnd", "volume", "quality_status"]
        status, data = self.dataset(format="csv")
        rows = list(csv.reader(io.StringIO(data.decode("utf-8-sig"))))
        self.assertEqual((status["rows"], status["name"], len(rows)), (105_000, "adjusted-prices_all.csv", 105_001))
        self.assertEqual(rows[:2], [header, ["S00", "2024-01-01", "10", "12", "9", "11", "5000", "ok"]])

        status, data = self.dataset(format="dta", label_lang="vi")
        table = pandas.read_stata(io.BytesIO(data))
        self.assertEqual((list(table.columns), len(table)), (header, 105_000))
        self.assertEqual((table["symbol"].iloc[-1], str(table["date"].iloc[-1])[:10], table["close_vnd"].sum()), ("S99", "2026-11-15", 1_155_000))

    def test_excel_of_several_years_and_more_than_fifty_symbols(self):
        wanted = ",".join(f"S{number:02}" for number in range(60))
        status, data = self.dataset(format="xlsx", label_lang="vi", symbols=wanted)
        self.assertEqual((status["rows"], status["sheets"]), (63_000, 1))
        book = load_workbook(io.BytesIO(data), read_only=True)
        self.assertEqual(book.sheetnames, ["Dữ liệu", "Mô tả cột"])
        rows = book["Dữ liệu"].iter_rows(min_row=6, max_row=7, values_only=True)
        self.assertEqual(next(rows)[1], "Ngày")
        self.assertEqual(next(rows), ("S00", datetime(2024, 1, 1), 10, 12, 9, 11, 5000, "Hợp lệ"))

    def test_choices_are_checked(self):
        for body in ({"export": "archive", "params": {}}, {"export": "market", "params": {"dataset": "nope", "format": "csv"}},
                     {"export": "market", "params": {"dataset": "adjusted-prices", "format": "exe"}},
                     {"export": "market", "params": {"dataset": "adjusted-prices", "format": "csv", "columns": "1; DROP"}},
                     {"export": "market", "params": {"dataset": "adjusted-prices", "format": "csv", "symbols": "' OR 1"}},
                     {"export": "financials", "params": {"format": "csv", "tables": "sqlite_master", "scope": "market"}}):
            self.assertEqual(self.post("files", body).status_code, 400, body)
        job = self.post("files", {"export": "market", "params": {"dataset": "adjusted-prices", "format": "csv", "symbols": "NONE"}}).json
        self.assertEqual(self.wait(job["id"])["error"], "NO_DATA")


class BookTests(unittest.TestCase):
    def test_long_tables_continue_on_a_new_sheet(self):
        output = io.BytesIO()
        with patch.object(xlsx, "SHEET_ROWS", 3):
            book = xlsx.Book(output, ["a & b", "text"])
            for number in range(5):
                book.add((number, "<x>\x00" if number else "y" * 40_000))
            book.close()
        self.assertEqual((book.sheets, book.cut), (3, 1))
        sheets = [list(sheet.values) for sheet in load_workbook(output).worksheets]
        self.assertEqual([len(rows) for rows in sheets], [3, 3, 2])
        self.assertEqual({rows[0] for rows in sheets}, {("a & b", "text")})
        self.assertEqual(load_workbook(output).sheetnames, ["Data", "Data 2", "Data 3"])
        self.assertEqual(sheets[1][1], (2, "<x>"))

    def test_numbers_keep_their_digits(self):
        output = io.BytesIO()
        book = xlsx.Book(output, ["n"])
        for value in (12345678901234567890, 0.1, float("inf"), None, -3):
            book.add((value,))
        book.close()
        self.assertEqual([row[0] for row in load_workbook(output).active.values],
                         ["n", "12345678901234567890", 0.1, "inf", None, -3])


if __name__ == "__main__":
    unittest.main()
