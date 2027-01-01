"""Run one read-only query in a process of its own. Started by ``backend.master.jobs``.

A heavy query would freeze the web worker that ran it, so it runs here at low priority,
with a memory limit, and stops when a file named ``cancel`` appears. Only questions shown
on the page have a deadline; a download may take as long as it needs.
"""

from __future__ import annotations

import csv
import fcntl
import json
import os
import resource
import shutil
import signal
import sqlite3
import sys
import time
from pathlib import Path

from backend.master.xlsx import Book

MEMORY = 2 * 1024 ** 3
KEEP_FREE = 5 * 1024 ** 3  # stop before the disk the website needs fills up
CELL_BYTES = 100_000_000
ROWS_AT_ONCE, FILES_AT_ONCE = 3, 2
PATIENCE = 5  # seconds a short question waits for its turn
SHOWN_CHARS, SHORT_CHARS, FULL_CELLS = 2000, 100, 4_000_000
EXACT_INTEGER = 2 ** 53  # browsers round larger numbers

READ = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_RECURSIVE}
PRAGMAS = {"table_info", "table_xinfo", "table_list", "index_list", "index_info", "index_xinfo", "foreign_key_list"}
OPERATORS = {"=": "=", "!=": "!=", ">": ">", ">=": ">=", "<": "<", "<=": "<="}


class Stop(Exception):
    """An expected end; ``code`` is for the page, the message for the owner."""

    def __init__(self, code: str, message: str = ""):
        super().__init__(message or code)
        self.code = code


class Halt(BaseException):
    """Ends a dataset from the timer; not an Exception, so no export code mistakes it for an error."""


def authorize(action, first, second, _database, _trigger):
    """Allow reading and nothing else: no writes, ATTACH, VACUUM, transactions or settings."""
    if action in READ:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_FUNCTION and (second or "").lower() not in {"load_extension", "fts3_tokenizer"}:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_PRAGMA and (first or "").lower() in PRAGMAS:
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def fold(value):
    """Lower case that also knows Vietnamese letters, which SQLite's own does not."""
    return None if value is None else str(value).casefold()


def quote(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


class Job:
    def __init__(self, request: dict):
        self.request = request
        self.folder = Path(request["folder"])
        self.deadline = float("inf")
        self.checked = 0.0
        self.reason: Stop | None = None
        self.saved = 0.0

    # ── limits ──────────────────────────────────────────────────────────────

    def check(self) -> int:
        """Called every few thousand steps of a query; a non-zero answer interrupts it."""
        now = time.monotonic()
        if now - self.checked < 0.1:
            return 0
        self.checked = now
        if (self.folder / "cancel").exists():
            self.reason = Stop("CANCELLED")
        elif now > self.deadline:
            self.reason = Stop("TIMEOUT")
        elif shutil.disk_usage(self.folder).free < KEEP_FREE:
            self.reason = Stop("DISK_FULL")
        return int(self.reason is not None)

    def take_turn(self, kind: str, places: int, wait: bool) -> int:
        """Hold one of a few places, released when this process ends."""
        started = time.monotonic()
        while True:
            for place in range(places):
                handle = os.open(self.folder.parent.parent / f"{kind}-{place}.lock", os.O_RDWR | os.O_CREAT, 0o600)
                try:
                    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    return handle
                except BlockingIOError:
                    os.close(handle)
            if not wait and time.monotonic() - started > PATIENCE:
                raise Stop("BUSY")
            if (self.folder / "cancel").exists():
                raise Stop("CANCELLED")
            time.sleep(0.2)

    def step(self, **progress) -> None:
        """Report how far a file is, at most once a second."""
        if time.monotonic() - self.saved > 1:
            self.saved = time.monotonic()
            self.save(state="building", **progress)

    def dataset(self) -> dict:
        """A ready-made dataset. Its code does not know about cancelling, so a timer looks after that."""
        def look(*_):
            if self.check():
                raise Halt
        signal.signal(signal.SIGALRM, look)
        signal.setitimer(signal.ITIMER_REAL, 0.5, 0.5)
        self.step()
        try:
            from backend.master import dataset

            answer = dataset.build(self, self.request["export"], self.request["params"])
        except Halt:
            raise self.reason from None
        except dataset.NoData:
            raise Stop("NO_DATA") from None
        except MemoryError:
            raise Stop("TOO_LARGE") from None
        except sqlite3.OperationalError:
            if self.reason:
                raise self.reason from None
            raise
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
        return {"state": "ready", "size": (self.folder / "file").stat().st_size, **answer}

    # ── the query ───────────────────────────────────────────────────────────

    def open(self) -> sqlite3.Connection:
        path = Path(self.request["path"])
        connection = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True, timeout=5)
        connection.set_progress_handler(self.check, 20_000)
        if connection.execute("PRAGMA journal_mode").fetchone()[0] != "wal":
            # Here a long read would keep the data updaters from saving, so read a copy.
            copy = self.folder / "copy.sqlite"
            target = sqlite3.connect(copy)
            connection.backup(target)
            target.close()
            connection.close()
            connection = sqlite3.connect(f"{copy.as_uri()}?mode=ro", uri=True)
            connection.set_progress_handler(self.check, 20_000)
        connection.execute("PRAGMA query_only=ON")
        connection.enable_load_extension(False)
        connection.setlimit(sqlite3.SQLITE_LIMIT_ATTACHED, 0)
        connection.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, CELL_BYTES)
        connection.create_function("fold", 1, fold, deterministic=True)
        connection.text_factory = lambda raw: raw.decode("utf-8", "replace")
        connection.set_authorizer(authorize)
        return connection

    def tables(self, connection: sqlite3.Connection) -> list[dict]:
        found = connection.execute("PRAGMA main.table_list").fetchall()
        return [
            {"name": name, "view": kind == "view", "rowid": kind == "table" and not without_rowid,
             "columns": [{"name": row[1], "type": row[2], "key": row[5] > 0}
                         for row in connection.execute(f"PRAGMA main.table_xinfo({quote(name)})")]}
            for _schema, name, kind, _count, without_rowid, *_ in sorted(found, key=lambda row: row[1].lower())
            if kind in {"table", "view", "virtual"} and not name.startswith("sqlite_")
        ]

    def statement(self, connection: sqlite3.Connection, count: bool = False) -> tuple[str, list]:
        """The owner's own SQL, or one built from a table's real names and bound values."""
        request = self.request
        if request.get("sql") is not None:
            return request["sql"], []
        table = next((item for item in self.tables(connection) if item["name"] == request.get("table")), None)
        if table is None:
            raise Stop("BAD_REQUEST", "No such table")
        types = {column["name"]: column["type"] for column in table["columns"]}
        chosen = request.get("columns") or list(types)
        where, values = [], []
        for item in request.get("filters") or []:
            column, operator, value = item["column"], item["operator"], item.get("value", "")
            if column not in types:
                raise Stop("BAD_REQUEST", "No such column")
            name = quote(column)
            if operator == "contains":
                where.append(f"instr(fold({name}), ?) > 0")
                values.append(fold(value))
            elif operator == "empty":
                where.append(f"({name} IS NULL OR {name} = '')")
            elif operator == "filled":
                where.append(f"({name} IS NOT NULL AND {name} != '')")
            elif operator in OPERATORS:
                where.append(f"{name} {OPERATORS[operator]} ?")
                if not types[column]:  # an untyped column does not convert the value itself
                    try:
                        value = float(value)
                    except ValueError:
                        pass
                values.append(value)
            else:
                raise Stop("BAD_REQUEST", "No such filter")
        sort = request.get("sort")
        if any(name not in types for name in [*chosen, *([sort] if sort else [])]):
            raise Stop("BAD_REQUEST", "No such column")
        sql = f"SELECT {'COUNT(*)' if count else ', '.join(map(quote, chosen))} FROM main.{quote(table['name'])}"
        if where:
            sql += " WHERE " + " AND ".join(where)
        if sort and not count:
            sql += f" ORDER BY {quote(sort)} {'DESC' if request.get('descending') else 'ASC'}"
            if table["rowid"] and "rowid" not in {name.lower() for name in types}:
                sql += ", rowid"  # equal values keep their order from page to page
        return sql, values

    def select(self, connection: sqlite3.Connection, count: bool = False) -> sqlite3.Cursor:
        cursor = connection.execute(*self.statement(connection, count))
        if cursor.description is None:
            raise Stop("BAD_SQL", "No SELECT statement")
        return cursor

    # ── answers ─────────────────────────────────────────────────────────────

    def rows(self, connection: sqlite3.Connection) -> dict:
        started = time.monotonic()
        limit, offset, spent, rows = self.request["limit"], self.request["offset"], 0, []
        if self.request.get("sql") is None:
            sql, values = self.statement(connection)
            cursor = connection.execute(f"{sql} LIMIT ? OFFSET ?", [*values, limit + 1, offset])
        else:
            cursor = self.select(connection)
            for _ in range(offset):
                if cursor.fetchone() is None:
                    break
        more = False
        for row in cursor:
            if len(rows) == limit:
                more = True
                break
            cells = []
            for value in row:
                if isinstance(value, bytes):
                    value = f"<{len(value)} bytes>"
                elif isinstance(value, int) and abs(value) > EXACT_INTEGER or value in (float("inf"), float("-inf")):
                    value = str(value)
                elif isinstance(value, str):
                    longest = SHOWN_CHARS if spent < FULL_CELLS else SHORT_CHARS
                    if len(value) > longest:
                        value = value[:longest] + "…"
                    spent += len(value)
                cells.append(value)
            rows.append(cells)
        return {"columns": [item[0] for item in cursor.description], "rows": rows, "more": more,
                "seconds": round(time.monotonic() - started, 3)}

    def save(self, **status) -> None:
        temporary = self.folder / "status.tmp"
        temporary.write_text(json.dumps({**self.request["about"], **status}), encoding="utf-8")
        temporary.replace(self.folder / "status.json")

    def file(self, connection: sqlite3.Connection) -> dict:
        cursor = self.select(connection)
        header = [item[0] for item in cursor.description]
        path, count = self.folder / "file", 0

        def each_row():
            nonlocal count
            for row in cursor:
                yield row
                count += 1
                if count % 2000 == 0:
                    if self.check():
                        raise self.reason
                    self.step(rows=count)

        extra = {}
        if self.request["format"] == "xlsx":
            book = Book(path, header)
            for row in each_row():
                book.add(row)
            book.close()
            extra = {"sheets": book.sheets, "cut": book.cut}
        else:
            with path.open("w", encoding="utf-8-sig", newline="", errors="replace") as output:
                writer = csv.writer(output)
                writer.writerow(header)
                writer.writerows([csv_cell(value) for value in row] for row in each_row())
        return {"state": "ready", "rows": count, "size": path.stat().st_size, **extra}

    def run(self) -> dict:
        action = self.request["action"]
        is_file = action == "file"
        turn = self.take_turn("file" if is_file else "rows", FILES_AT_ONCE if is_file else ROWS_AT_ONCE, is_file)
        if not is_file:
            self.deadline = time.monotonic() + self.request["seconds"]
            # Ends the process even where SQLite does not call check().
            signal.alarm(self.request["seconds"] + 20)
        connection = None
        try:
            if self.request.get("export"):
                return self.dataset()
            connection = self.open()
            if action == "tables":
                return {"tables": self.tables(connection)}
            if action == "count":
                return {"count": self.select(connection, count=True).fetchone()[0]}
            return self.file(connection) if is_file else self.rows(connection)
        except MemoryError:
            raise Stop("TOO_LARGE") from None
        except (sqlite3.Error, sqlite3.Warning, OverflowError, ValueError) as error:
            if self.reason:
                raise self.reason from None
            message = str(error)
            denied = any(text in message for text in ("not authorized", "authorization denied", "prohibited", "readonly"))
            raise Stop("READ_ONLY" if denied else "BAD_SQL", message) from None
        finally:
            if connection:
                connection.close()
            os.close(turn)


def csv_cell(value):
    if isinstance(value, bytes):
        return value.hex()
    # As in the public exports: a spreadsheet must not run downloaded text as a formula.
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@", "\t", "\r", "\n")):
        return "'" + value
    return value


def main() -> None:
    os.nice(15)
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))
    job = Job(json.load(sys.stdin))
    is_file = job.request["action"] == "file"
    try:
        answer = job.run()
    except Stop as stop:
        answer = {"error": stop.code, "message": str(stop)}
    except Exception as error:
        answer = {"error": "FAILED", "message": f"{type(error).__name__}: {error}"}
    if not is_file:
        json.dump(answer, sys.stdout, ensure_ascii=False)
        return
    (job.folder / "copy.sqlite").unlink(missing_ok=True)
    shutil.rmtree(job.folder / "tmp", ignore_errors=True)
    if "error" in answer:
        for name in ("file", "packed"):
            (job.folder / name).unlink(missing_ok=True)
        answer["state"] = "failed"
    job.save(**answer)


if __name__ == "__main__":
    main()
