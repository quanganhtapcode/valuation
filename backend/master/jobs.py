"""Start, follow and cancel the worker processes behind the /master page.

``rows/<id>`` lasts for one question. ``files/<id>`` keeps a finished download for a day:
``status.json``, ``file`` and a ``lock`` held for as long as its worker is alive.
"""

from __future__ import annotations

import fcntl
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

from backend.db import ROOT
from backend.master import auth
from backend.services.capped import capped

# The site's proxies give up on a silent request after 60 seconds.
ROWS_SECONDS = 45
KEEP_SECONDS = 24 * 60 * 60
# For one file, however long it takes. Questions on the page only need the worker's own 2 GB limit.
FILE_LIMITS = {"memory": "2G", "cores": 3}
ID = re.compile(r"[0-9a-f]{32}")


def _folder(kind: str, job_id: str) -> Path:
    if not ID.fullmatch(job_id):
        raise ValueError("Invalid id")
    return auth.HOME / kind / job_id


def _spawn(request: dict, **options) -> subprocess.Popen:
    # Where a database was moved to; no other setting of the site reaches the worker.
    moved = {name: value for name, value in os.environ.items() if name.endswith("_DB_PATH")}
    scratch = Path(request["folder"]) / "tmp"
    scratch.mkdir(exist_ok=True)
    command = [sys.executable, "-m", "backend.master.worker"]
    process = subprocess.Popen(
        capped(command, **FILE_LIMITS) if request["action"] == "file" else command, cwd=ROOT, stdin=subprocess.PIPE, start_new_session=True,
        # Temporary files belong on the disk: /tmp is held in memory. More number threads only reserve memory.
        env={**moved, "PYTHONPATH": str(ROOT), "PATH": os.environ.get("PATH", ""), "OPENBLAS_NUM_THREADS": "1",
             "SQLITE_TMPDIR": request["folder"], "TMPDIR": str(scratch)}, **options)
    return process


def ask(job_id: str, request: dict) -> dict:
    """Run a short question and wait for its answer; other visitors are served meanwhile."""
    folder = _folder("rows", job_id)
    folder.mkdir(mode=0o700, parents=True)
    request = {**request, "folder": str(folder), "seconds": ROWS_SECONDS}
    process = _spawn(request, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:
        output, _ = process.communicate(json.dumps(request).encode(), timeout=ROWS_SECONDS + 5)
        return json.loads(output)
    except subprocess.TimeoutExpired:
        return {"error": "TIMEOUT", "message": ""}
    except ValueError:  # killed, most likely by its memory limit
        return {"error": "TOO_LARGE", "message": ""}
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
        shutil.rmtree(folder, ignore_errors=True)


def cancel(job_id: str) -> bool:
    for kind in ("rows", "files"):
        folder = _folder(kind, job_id)
        if folder.is_dir():
            (folder / "cancel").touch()
            return True
    return False


def _running(folder: Path) -> bool:
    handle = os.open(folder / "lock", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return False
    except BlockingIOError:
        return True
    finally:
        os.close(handle)


def file_status(job_id: str) -> dict | None:
    folder = _folder("files", job_id)
    if not folder.is_dir():
        return None
    running = _running(folder)
    try:
        status = json.loads((folder / "status.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if status["state"] in {"waiting", "building"} and not running:
        status.update(state="failed", error="FAILED", message="")
    return {"id": job_id, **status}


def file_path(job_id: str) -> Path | None:
    status = file_status(job_id)
    path = _folder("files", job_id) / "file"
    return path if status and status["state"] == "ready" and path.is_file() else None


def files() -> list[dict]:
    """Downloads of the last day, newest first."""
    folder = auth.HOME / "files"
    found = [file_status(path.name) for path in folder.iterdir() if ID.fullmatch(path.name)] if folder.is_dir() else []
    return sorted(filter(None, found), key=lambda item: -item["at"])


def remove_file(job_id: str) -> None:
    folder = _folder("files", job_id)
    if folder.is_dir() and not _running(folder):
        shutil.rmtree(folder, ignore_errors=True)


def sweep() -> None:
    for kind in ("rows", "files"):
        folder = auth.HOME / kind
        for path in folder.iterdir() if folder.is_dir() else []:
            try:
                if path.stat().st_mtime < time.time() - KEEP_SECONDS and not (kind == "files" and _running(path)):
                    shutil.rmtree(path, ignore_errors=True)
            except OSError:
                pass


def start_file(request: dict, about: dict) -> dict:
    """Build a file in the background and return its first status."""
    sweep()
    job_id = secrets.token_hex(16)
    folder = _folder("files", job_id)
    folder.mkdir(mode=0o700, parents=True)
    about = {**about, "at": time.time()}
    request = {**request, "action": "file", "folder": str(folder), "about": about}
    (folder / "status.json").write_text(json.dumps({**about, "state": "waiting"}), encoding="utf-8")
    handle = os.open(folder / "lock", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(handle, fcntl.LOCK_EX)
        # The worker inherits the lock, so the job counts as running until it ends.
        process = _spawn(request, pass_fds=[handle], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        process.stdin.write(json.dumps(request).encode())
        process.stdin.close()
    finally:
        os.close(handle)
    threading.Thread(target=process.wait, daemon=True).start()
    return {"id": job_id, **about, "state": "waiting"}
