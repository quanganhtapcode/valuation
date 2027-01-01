"""Password, sessions and sign-in limits of the owner's /master page.

Only hashes are stored: the password's in ``.env``, session tokens' in ``auth.sqlite``.
"""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
import os
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

from dotenv import dotenv_values
from werkzeug.security import check_password_hash

from backend.db import ROOT

ENV_FILE = ROOT / ".env"
ENV_NAME = "MASTER_PASSWORD_HASH"
# Outside data/, which the nightly backup uploads.
HOME = Path(os.getenv("MASTER_DIR") or "/var/cache/valuation-master")

SESSION_SECONDS = 12 * 60 * 60
# Wrong passwords allowed per visitor address, and from everyone together.
TRIES, TRIES_SECONDS = 5, 15 * 60
ALL_TRIES, ALL_TRIES_SECONDS = 100, 60 * 60


class NotConfigured(Exception):
    """No password has been set, so nobody can sign in."""


class WrongPassword(Exception):
    pass


class TooManyTries(Exception):
    def __init__(self, seconds: float):
        super().__init__("Too many wrong passwords")
        self.seconds = max(1, int(seconds))


def password_hash() -> str:
    """Read from the file each time, so a new password works without a restart."""
    return (dotenv_values(ENV_FILE, interpolate=False).get(ENV_NAME) or "").strip()


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


@contextmanager
def _store():
    HOME.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = HOME / "auth.sqlite"
    if not path.exists():
        os.close(os.open(path, os.O_CREAT | os.O_WRONLY, 0o600))
    connection = sqlite3.connect(path, timeout=5, isolation_level=None)
    try:
        connection.execute("CREATE TABLE IF NOT EXISTS sessions (id TEXT PRIMARY KEY, ends REAL, password TEXT)")
        connection.execute("CREATE TABLE IF NOT EXISTS tries (at REAL, visitor TEXT)")
        connection.execute("BEGIN IMMEDIATE")
        yield connection
        connection.execute("COMMIT")
    finally:
        connection.close()  # rolls back unless committed


def _visitor(address: str) -> str:
    """One IPv6 customer owns a whole /64, so count that as one visitor."""
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return "unknown"
    return str(ipaddress.ip_network(f"{ip}/64", strict=False)) if ip.version == 6 else str(ip)


def _record_try(visitor: str) -> None:
    """Count the try before checking the password, so parallel guesses cannot slip through."""
    now = time.time()
    with _store() as store:
        store.execute("DELETE FROM tries WHERE at < ?", (now - max(TRIES_SECONDS, ALL_TRIES_SECONDS),))
        for where, values, limit, seconds in (
            ("visitor = ?", [visitor], TRIES, TRIES_SECONDS),
            ("1", [], ALL_TRIES, ALL_TRIES_SECONDS),
        ):
            recent = store.execute(
                f"SELECT at FROM tries WHERE {where} AND at > ? ORDER BY at DESC LIMIT 1 OFFSET ?",
                (*values, now - seconds, limit - 1)).fetchone()
            if recent:
                raise TooManyTries(recent[0] + seconds - now)
        store.execute("INSERT INTO tries VALUES (?, ?)", (now, visitor))


def sign_in(password: str, address: str) -> str:
    """Return a new session token."""
    saved = password_hash()
    if not saved:
        raise NotConfigured
    visitor = _visitor(address)
    _record_try(visitor)
    if not check_password_hash(saved, password[:1024]):
        raise WrongPassword
    token = secrets.token_urlsafe(32)
    now = time.time()
    with _store() as store:
        store.execute("DELETE FROM tries WHERE visitor = ?", (visitor,))
        store.execute("DELETE FROM sessions WHERE ends < ?", (now,))
        store.execute("INSERT INTO sessions VALUES (?, ?, ?)", (_digest(token), now + SESSION_SECONDS, _digest(saved)))
    return token


def session_ends(token: str | None) -> float | None:
    """When this session ends; None if it is unknown, over or from before a password change."""
    saved = password_hash()
    if not token or not saved:
        return None
    with _store() as store:
        row = store.execute("SELECT ends FROM sessions WHERE id = ? AND ends > ? AND password = ?",
                            (_digest(token), time.time(), _digest(saved))).fetchone()
    return row[0] if row else None


def sign_out(token: str) -> None:
    with _store() as store:
        store.execute("DELETE FROM sessions WHERE id = ?", (_digest(token),))


def csrf_token(token: str) -> str:
    """Tied to the session; only a page that can read our replies knows it."""
    return hmac.new(token.encode(), b"csrf", hashlib.sha256).hexdigest()
