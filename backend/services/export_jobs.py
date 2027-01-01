"""Build large export files outside the web workers.

A finished export blocks nothing: each file is built once by a separate low-priority
process, kept in R2, and reused until its source data or the export code changes.
Files live in ``EXPORT_DIR/<key>/``: ``request.json``, ``progress.json``, ``result.json``
and a ``lock`` held for as long as the building process is alive.
"""

from __future__ import annotations

import fcntl
import hashlib
import inspect
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qsl, urlencode

from backend.db import ROOT, db_file
from backend.services.capped import capped, disk_full

logger = logging.getLogger(__name__)

# On disk: /tmp is held in memory on the server, and a full pack is hundreds of megabytes.
EXPORT_DIR = ROOT / "data" / "export-jobs"
# Written by automation/excel_updater.py after it refreshes the Vietcap workbooks in R2.
VIETCAP_STATE = ROOT / "automation" / "backups" / "excel_update_state.json"
KEEP_SECONDS = 36 * 60 * 60
KEEP_LOCAL_BYTES = 30 * 1024 * 1024  # larger files stay only in R2
RETRY_FAILED_SECONDS = 30
MAX_WAITING = 8
# For one file. The largest public one needs 420 MB and 40 seconds.
LIMITS = {"memory": "1G", "cores": 1, "seconds": 30 * 60}
# Request details that do not change the file.
IGNORED_PARAMS = {"schema", "nocache", "cache", "kind"}
CODE_FILES = (
    "backend/routes/downloads.py", "backend/routes/market_exports.py",
    "backend/services/market_workbook.py", "backend/services/mark.py", "backend/services/stata_export.py", "backend/services/workbook_style.py", "backend/services/macro_workbook.py",
    "backend/services/financial_export/metrics.py", "backend/services/financial_export/statements.py", "backend/services/macro_names.py", "backend/services/macro_series.py", "backend/services/export_labels.py",
    "config/vietcap_layouts.json",
    "frontend-next/public/ticker_data.json",
    "backend/assets/banner-vi.png", "backend/assets/banner-en.png",
)

_progress_file: Path | None = None


class TooBusy(Exception):
    """Too many exports are already waiting."""


def packs(lang: str = "vi") -> list[dict]:
    """Ready-made downloads of everything; ``--warm`` prepares them after each data refresh."""
    query = (f"scope=market&exchanges=HOSE,HNX,UPCOM&period_kind=all&to_year={time.localtime().tm_year}"
             f"&label_lang={lang}&format=csv&from_year=2000"
             "&tables=income_statement,balance_sheet,cash_flow,note,stock_metrics,stock_metrics_history")
    return [{"id": "csv", "kind": "financials", "query": query}]


def _clean(query: str) -> list[tuple[str, str]]:
    return sorted((key, value) for key, value in parse_qsl(query) if key not in IGNORED_PARAMS)


def _modified(path: str | Path) -> int:
    times = []
    for name in (str(path), f"{path}-wal"):
        try:
            times.append(os.stat(name).st_mtime_ns)
        except OSError:
            pass
    return max(times, default=0)


def vietcap_updated() -> float | None:
    """When the Vietcap workbooks in R2 were last refreshed."""
    try:
        return datetime.fromisoformat((_read(VIETCAP_STATE) or {})["last_success_at"]).timestamp()
    except (KeyError, TypeError, ValueError):
        return None


def _sources(kind: str, params: dict[str, str]) -> list:
    if kind == "archive":
        # The week covers files replaced outside a full refresh.
        return [vietcap_updated(), time.strftime("%G-%V")]
    if kind == "market":
        from backend.routes.market_exports import DATASETS

        dataset = DATASETS.get(params.get("dataset", ""))
        return [_modified(dataset.path())] if dataset else []
    tables = params.get("tables", "")
    names = ["financials"] + (["stats_financial"] if "stock_metrics" in tables or not tables else [])
    return [_modified(db_file(name)) for name in names]


def job_key(kind: str, query: str) -> str:
    pairs = _clean(query)
    code = [_modified(ROOT / name) for name in CODE_FILES]
    code += [_modified(path) for path in sorted((ROOT / "backend/services/financial_export").glob("*.py"))]
    text = json.dumps([kind, pairs, _sources(kind, dict(pairs)), code])
    return hashlib.sha256(text.encode()).hexdigest()[:32]


def _read(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _write(path: Path, value: dict) -> None:
    temporary = path.with_suffix(f".{os.getpid()}.tmp")
    temporary.write_text(json.dumps(value), encoding="utf-8")
    temporary.replace(path)


def _lock(path: Path, wait: bool = False) -> int | None:
    handle = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
        return handle
    except BlockingIOError:
        os.close(handle)
        return None


def _running(folder: Path) -> bool:
    handle = _lock(folder / "lock")
    if handle is None:
        return True
    os.close(handle)
    return False


def status(key: str) -> dict | None:
    """Ready, failed, building or waiting; None when nobody has asked for this file."""
    folder = EXPORT_DIR / key
    result = _read(folder / "result.json")
    if result:
        return result
    if folder.is_dir() and _running(folder):
        return {"state": "waiting", **(_read(folder / "progress.json") or {})}
    # Ended without an answer: stopped by its limits. Asking again at once would only repeat that.
    try:
        ended = (folder / "progress.json").stat().st_mtime
    except OSError:
        return None
    return {"state": "failed", "status": 500, "error": "The export needed too much memory or time.", "at": ended}


def start(kind: str, query: str) -> tuple[str, dict]:
    """Return the job for this request, starting it unless it is done or under way."""
    key = job_key(kind, query)
    folder = EXPORT_DIR / key
    current = status(key)
    if current and current["state"] == "ready":
        os.utime(folder / "result.json")
        return key, current
    if current and (current["state"] != "failed" or time.time() - current["at"] < RETRY_FAILED_SECONDS):
        return key, current
    sweep()
    if sum(_running(path) for path in EXPORT_DIR.iterdir() if path.is_dir()) >= MAX_WAITING or disk_full(EXPORT_DIR):
        raise TooBusy
    folder.mkdir(mode=0o700, exist_ok=True)
    handle = _lock(folder / "lock")
    if handle is None:  # another web worker started it just now
        return key, {"state": "waiting"}
    try:
        for name in ("result.json", "progress.json"):
            (folder / name).unlink(missing_ok=True)
        _write(folder / "request.json", {"kind": kind, "query": urlencode(_clean(query))})
        # The child inherits the lock, so the job counts as running from this moment.
        subprocess.Popen(
            capped([sys.executable, "-m", "backend.services.export_jobs", key], **LIMITS),
            cwd=ROOT, pass_fds=[handle], start_new_session=True, stdin=subprocess.DEVNULL,
            env={**os.environ, "PYTHONPATH": str(ROOT)},
        )
    finally:
        os.close(handle)
    return key, {"state": "waiting"}


def wait(key: str, seconds: float) -> dict | None:
    """Poll with short sleeps, which let the web worker serve other requests."""
    deadline = time.monotonic() + seconds
    while (current := status(key)) and current["state"] not in {"ready", "failed"}:
        if time.monotonic() > deadline:
            break
        time.sleep(0.25)
    return current


def local_file(key: str) -> Path | None:
    path = EXPORT_DIR / key / "file"
    return path if path.is_file() else None


def remote_url(result: dict, expires: int = 3600) -> str | None:
    if not result.get("object"):
        return None
    from backend.r2 import get_r2_client

    client = get_r2_client()
    if not client.is_configured:
        return None
    return client._client.generate_presigned_url("get_object", ExpiresIn=expires, Params={
        "Bucket": client.bucket_name, "Key": result["object"],
        "ResponseContentDisposition": f'attachment; filename="{result["name"]}"',
    })


def sweep() -> None:
    """Drop exports nobody asked for lately, here and in R2."""
    EXPORT_DIR.mkdir(mode=0o700, exist_ok=True)
    cutoff = time.time() - KEEP_SECONDS
    for folder in EXPORT_DIR.iterdir():
        if not folder.is_dir():
            continue
        result = _read(folder / "result.json") or {}
        marker = folder / ("result.json" if result else "lock")
        if not marker.exists() or marker.stat().st_mtime > cutoff or _running(folder):
            continue
        try:
            if result.get("object"):
                from backend.r2 import get_r2_client

                client = get_r2_client()
                client._client.delete_object(Bucket=client.bucket_name, Key=result["object"])
            shutil.rmtree(folder)
        except Exception:
            logger.exception("Could not remove export %s", folder.name)


def report(done: int, total: int) -> None:
    """Called by the export code; does nothing outside a job."""
    if _progress_file:
        _write(_progress_file, {"state": "building", "done": done, "total": total})


def _view(kind: str):
    from backend.routes import downloads, market_exports

    return inspect.unwrap({
        "financials": downloads.financial_bulk_export,
        "market": market_exports.export_market,
        "archive": downloads.stock_excel_bulk,
    }[kind])


def _slow(kind: str, params: dict[str, str]) -> bool:
    return (kind == "archive" or params.get("format") in {"xlsx", "dta"}) and params.get("scope") in {"market", "industry"}


def _upload(path: Path, key: str, result: dict) -> str | None:
    from boto3.s3.transfer import TransferConfig

    from backend.r2 import get_r2_client

    client = get_r2_client()
    if not client.is_configured:
        return None
    name = f"exports/{key}/{result['name']}"
    client._client.upload_file(str(path), client.bucket_name, name, ExtraArgs={"ContentType": result["type"]},
                               Config=TransferConfig(max_concurrency=2))
    return name


def _file_name(params: dict[str, str], name: str) -> str:
    """Say what is inside: ``FPT-VCB_2018-2026.zip`` rather than ``financial-statements.zip``."""
    if name.endswith(".dta") or "from_year" not in params:
        return name
    symbols = [item for item in re.split(r"[^A-Z0-9]+", params.get("tickers", "").upper()) if item]
    scope = params.get("scope", "ticker")
    subject = {"market": "market", "industry": "industry"}.get(scope) or ("-".join(symbols) if len(symbols) <= 5 else f"{len(symbols)}-tickers")
    kind = {"xlsx": "excel", "dta": "stata"}.get(params.get("format", ""), "csv")
    years = "-".join(re.sub(r"\D", "", params.get(field, "")) for field in ("from_year", "to_year"))
    return f"financials-{subject}-{kind}_{years}{Path(name).suffix}"


def _build(key: str) -> dict:
    from flask import Flask

    folder = EXPORT_DIR / key
    job = _read(folder / "request.json")
    with Flask(__name__).test_request_context(f"/?{job['query']}"):
        response = _view(job["kind"])()
        response, code = response if isinstance(response, tuple) else (response, response.status_code)
        if code >= 400:
            return {"state": "failed", "status": code, "error": (response.get_json(silent=True) or {}).get("error", "")}
        response.direct_passthrough = False
        path = folder / "file"
        with path.open("wb") as output:
            for chunk in response.iter_encoded():
                output.write(chunk)
        response.close()
    name = response.headers["Content-Disposition"].split("filename=")[-1].split(";")[0].strip('"')
    result = {
        "state": "ready",
        "name": _file_name(dict(parse_qsl(job["query"])), name) if job["kind"] == "financials" else name,
        "type": response.mimetype, "size": path.stat().st_size, "rows": response.headers.get("X-Export-Rows"),
    }
    try:
        result["object"] = _upload(path, key, result)
    except Exception:
        logger.exception("Export upload failed; serving the local copy")
    if result.get("object") and result["size"] > KEEP_LOCAL_BYTES:
        path.unlink()
    return result


def run(key: str) -> None:
    global _progress_file

    folder = EXPORT_DIR / key
    os.nice(19)
    job = _read(folder / "request.json")
    # One long and one short export at a time, so small requests never wait for a full pack.
    params = dict(parse_qsl(job["query"]))
    lane = "long" if _slow(job["kind"], params) else "short"
    turn = _lock(EXPORT_DIR / f"{lane}.lock", wait=True)
    _progress_file = folder / "progress.json"
    report(0, 0)
    try:
        result = _build(key)
    except Exception as error:
        logger.exception("Export job failed")
        result = {"state": "failed", "status": 500, "error": type(error).__name__}
    finally:
        _progress_file = None
        os.close(turn)
    _write(folder / "result.json", {**result, "at": time.time()})


def clean() -> int:
    """Every hour: drop old files, also when nobody asks for new ones."""
    from backend.master.jobs import sweep as sweep_master

    sweep()
    sweep_master()
    return 0


def warm() -> int:
    failed = 0
    for pack in packs("vi"):
        key, current = start(pack["kind"], pack["query"])
        current = wait(key, 60 * 60) if current["state"] != "ready" else current
        logger.info("%s: %s", pack["id"], current)
        failed += not current or current["state"] != "ready"
    return int(failed > 0)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
    # The export code imports this module by name; run that copy so report() sees the progress file.
    from backend.services import export_jobs

    task = {"--warm": export_jobs.warm, "--clean": export_jobs.clean}.get(sys.argv[1])
    sys.exit(task() if task else export_jobs.run(sys.argv[1]))
