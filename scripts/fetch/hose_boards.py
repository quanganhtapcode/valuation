#!/usr/bin/env python3
"""Fetch the HOSE Prime / Standard Board classification into vci_company.sqlite.

HOSE reviews the boards yearly and moves flagged shares within days, so this
runs with the daily company refresh. A partial response never replaces the
stored list.

Usage:
  python scripts/fetch/hose_boards.py
  python scripts/fetch/hose_boards.py --db /path/out.sqlite
"""

from __future__ import annotations

import argparse
import datetime as dt
import sqlite3
from contextlib import closing
from pathlib import Path

import requests

URL = "https://trading.vietcap.com.vn/api/price/v1/w/priceboard/tickers/price/group"
BOARDS = ("PRIME", "STANDARD")
DEFAULT_DB = Path(__file__).resolve().parents[2] / "data" / "sqlite" / "vci_company.sqlite"
# Reject a refresh that loses more than this share of a stored board.
MAX_DROP = 0.3


def fetch_board(board: str) -> set[str]:
    response = requests.post(
        URL,
        json={"group": board},
        headers={"User-Agent": "Mozilla/5.0", "Origin": "https://trading.vietcap.com.vn"},
        timeout=30,
    )
    response.raise_for_status()
    return {
        str(item["s"]).strip().upper()
        for item in response.json()
        if item.get("s") and item.get("st") == "STOCK"
    }


def store_boards(conn: sqlite3.Connection, boards: dict[str, set[str]], fetched_at: str) -> None:
    """Replace the stored list in one transaction, or raise and keep it."""
    if any(not boards.get(board) for board in BOARDS):
        raise ValueError("A board came back empty")
    if boards["PRIME"] & boards["STANDARD"]:
        raise ValueError("A share is on both boards")
    with conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS hose_boards (
                   ticker     TEXT PRIMARY KEY,
                   board      TEXT NOT NULL CHECK (board IN ('PRIME', 'STANDARD')),
                   fetched_at TEXT NOT NULL
               )"""
        )
        stored = dict(conn.execute("SELECT board, COUNT(*) FROM hose_boards GROUP BY board"))
        for board in BOARDS:
            if len(boards[board]) < stored.get(board, 0) * (1 - MAX_DROP):
                raise ValueError(f"{board} fell from {stored[board]} to {len(boards[board])} shares")
        conn.execute("DELETE FROM hose_boards")
        conn.executemany(
            "INSERT INTO hose_boards VALUES (?, ?, ?)",
            [(ticker, board, fetched_at) for board in BOARDS for ticker in sorted(boards[board])],
        )
        # Names and sectors come from the company directory, so they stay in step with it.
        conn.execute("DROP VIEW IF EXISTS hose_board_list")
        conn.execute(
            """CREATE VIEW hose_board_list AS
               SELECT b.ticker, b.board, c.organ_name, c.en_organ_name,
                      c.icb_name3, b.fetched_at
               FROM hose_boards AS b LEFT JOIN companies AS c ON c.ticker = b.ticker"""
        )


def refresh_boards(db_path: Path) -> dict[str, int]:
    boards = {board: fetch_board(board) for board in BOARDS}
    fetched_at = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()
    with closing(sqlite3.connect(db_path, timeout=30)) as conn:
        store_boards(conn, boards, fetched_at)
    return {board: len(tickers) for board, tickers in boards.items()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Fetch HOSE Prime / Standard boards")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    print(refresh_boards(parser.parse_args().db))
