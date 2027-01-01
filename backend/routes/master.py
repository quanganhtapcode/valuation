"""The owner's private data page: sign in, browse tables, run read-only SQL, download files.

Every route needs a session except ``session`` and ``login``. Only the website's own server
may call them: nginx always sends its public host name, so a local one cannot come from outside.
"""

from __future__ import annotations

import logging
import re
import time
from urllib.parse import urlsplit

from flask import Blueprint, g, jsonify, request, send_file

from backend.master import auth, jobs
from backend.master.sources import source_file, sources

logger = logging.getLogger(__name__)
master_bp = Blueprint("master", __name__, url_prefix="/api/master")

COOKIE = "__Host-master"
LOCAL_HOSTS = {"127.0.0.1", "localhost"}
OPEN_ROUTES = {"master.session", "master.login"}
MAX_BODY = 256 * 1024
MAX_PAGE = 200
STATUS = {"BUSY": 429, "TIMEOUT": 408, "CANCELLED": 409, "TOO_LARGE": 413, "DISK_FULL": 507, "FAILED": 500}


def fail(code: str, status: int, message: str = "", **extra):
    return jsonify({"error": {"code": code, "message": message, **extra}}), status


@master_bp.before_request
def guard():
    if urlsplit(f"//{request.host}").hostname not in LOCAL_HOSTS:
        return fail("NOT_FOUND", 404)
    g.token = request.cookies.get(COOKIE)
    g.ends = auth.session_ends(g.token)
    if request.method not in {"GET", "HEAD"}:
        # Other quanganh.org sites count as "same site" for cookies, so compare the exact origin.
        origin = urlsplit(request.headers.get("Origin", "")).netloc
        if not origin or origin != request.headers.get("X-Forwarded-Host"):
            return fail("WRONG_ORIGIN", 403)
        if (request.content_length or 0) > MAX_BODY:
            return fail("TOO_LARGE", 413)
        if not isinstance(request.get_json(silent=True), dict):
            return fail("BAD_REQUEST", 400)
    if request.endpoint in OPEN_ROUTES:
        return None
    if not g.ends:
        return fail("UNAUTHORIZED", 401)
    if request.method not in {"GET", "HEAD"}:
        sent = request.headers.get("X-CSRF-Token", "")
        if not auth.hmac.compare_digest(sent.encode(), auth.csrf_token(g.token).encode()):
            return fail("WRONG_TOKEN", 403)
    return None


@master_bp.after_request
def private(response):
    for name in ("Cache-Control", "CDN-Cache-Control", "Cloudflare-CDN-Cache-Control"):
        response.headers[name] = "private, no-store"
    response.headers["X-Robots-Tag"] = "noindex, nofollow"
    return response


@master_bp.get("/session")
def session():
    body = {"configured": bool(auth.password_hash()), "signed_in": bool(g.ends)}
    if g.ends:
        body.update(csrf=auth.csrf_token(g.token), ends=g.ends)
    return jsonify(body)


@master_bp.post("/login")
def login():
    visitor = request.headers.get("X-Real-IP", "")
    try:
        token = auth.sign_in(str(request.json.get("password", "")), visitor)
    except auth.NotConfigured:
        return fail("NOT_CONFIGURED", 503)
    except auth.TooManyTries as limit:
        logger.warning("Master sign-in blocked for %s", visitor)
        return fail("TOO_MANY_TRIES", 429, seconds=limit.seconds)
    except auth.WrongPassword:
        logger.warning("Master sign-in failed for %s", visitor)
        return fail("WRONG_PASSWORD", 401)
    response = jsonify({"signed_in": True, "csrf": auth.csrf_token(token)})
    response.set_cookie(COOKIE, token, max_age=auth.SESSION_SECONDS, path="/",
                        secure=True, httponly=True, samesite="Strict")
    return response


@master_bp.post("/logout")
def logout():
    auth.sign_out(g.token)
    response = jsonify({"signed_in": False})
    response.delete_cookie(COOKIE, path="/", secure=True, httponly=True, samesite="Strict")
    return response


@master_bp.get("/sources")
def source_list():
    return jsonify({"sources": sources()})


def query() -> dict:
    """The checked part of a request that says which rows are wanted."""
    body = request.json
    path = source_file(str(body.get("db", "")))
    if path is None:
        raise ValueError("No such database")
    wanted = {"path": str(path)}
    if body.get("sql") is not None:
        if not isinstance(body["sql"], str) or not body["sql"].strip():
            raise ValueError("Empty SQL")
        return {**wanted, "sql": body["sql"]}
    filters = body.get("filters") or []
    columns = body.get("columns") or []
    if (not isinstance(filters, list) or len(filters) > 20 or not isinstance(columns, list)
            or not all(isinstance(item, dict) and isinstance(item.get("column"), str)
                       and isinstance(item.get("operator"), str) and isinstance(item.get("value", ""), str)
                       for item in filters)
            or not all(isinstance(name, str) for name in columns)
            or not isinstance(body.get("sort") or "", str) or not isinstance(body.get("table") or "", str)):
        raise ValueError("Invalid filters")
    return {**wanted, "table": body.get("table"), "filters": filters, "columns": columns,
            "sort": body.get("sort") or None, "descending": bool(body.get("descending"))}


def answer(**more):
    try:
        job_id = str(request.json.get("id") or jobs.secrets.token_hex(16))
        result = jobs.ask(job_id, {**query(), **more})
    except (ValueError, FileExistsError) as error:
        return fail("BAD_REQUEST", 400, str(error))
    if "error" in result:
        return fail(result["error"], STATUS.get(result["error"], 400), result["message"])
    return jsonify(result)


@master_bp.post("/tables")
def tables():
    return answer(action="tables")


@master_bp.post("/rows")
def rows():
    try:
        offset = max(0, int(request.json.get("offset", 0)))
        limit = min(MAX_PAGE, max(1, int(request.json.get("limit", 50))))
    except (TypeError, ValueError):
        return fail("BAD_REQUEST", 400)
    return answer(action="rows", offset=offset, limit=limit)


@master_bp.post("/count")
def count():
    if request.json.get("sql") is not None:
        return fail("BAD_REQUEST", 400)
    return answer(action="count")


@master_bp.post("/cancel/<job_id>")
def cancel(job_id: str):
    if not jobs.ID.fullmatch(job_id):
        return fail("BAD_REQUEST", 400)
    return jsonify({"cancelled": jobs.cancel(job_id)})


@master_bp.get("/files")
def file_list():
    return jsonify({"files": jobs.files()})


DATASET_PARAMS = {
    "market": {"dataset", "format", "layout", "label_lang", "shape", "columns", "from", "to", "symbols"},
    "financials": {"format", "tables", "scope", "tickers", "exchanges", "sectors", "from_year", "to_year",
                   "period_kind", "label_lang", "delivery"},
}


def dataset_params(kind: str, params) -> dict[str, str]:
    """The checked choices for a ready-made dataset, whose own code checks them again."""
    if kind not in DATASET_PARAMS or not isinstance(params, dict) or set(params) - DATASET_PARAMS[kind]:
        raise ValueError("Unknown choices")
    if not all(isinstance(value, str) for value in params.values()) or params.get("label_lang", "vi") not in {"vi", "en"}:
        raise ValueError("Invalid choices")
    if kind == "market":
        from backend.routes.market_exports import DATASETS, export_query

        if params.get("dataset") not in DATASETS:
            raise ValueError("No such dataset")
        export_query(DATASETS[params["dataset"]], params, unlimited=True)
    else:
        tables = {"income_statement", "balance_sheet", "cash_flow", "note", "stock_metrics", "stock_metrics_history"}
        if (not set(params.get("tables", "").split(",")) <= tables or params.get("scope") not in {"ticker", "industry", "market"}
                or params.get("period_kind") not in {"all", "year", "quarter"}
                or not all(re.fullmatch(r"\d{4}", params.get(name, "")) for name in ("from_year", "to_year"))):
            raise ValueError("Invalid choices")
    return params


def new_dataset(kind: str):
    try:
        params = dataset_params(kind, request.json.get("params"))
    except (ValueError, OverflowError) as error:
        return fail("BAD_REQUEST", 400, str(error))
    if params.get("format") not in {"csv", "xlsx", "dta"}:
        return fail("BAD_REQUEST", 400)
    about = {"name": params.get("dataset", kind), "db": "", "table": "", "sql": ""}
    return jsonify(jobs.start_file({"export": kind, "params": params}, about)), 202


@master_bp.post("/files")
def new_file():
    if request.json.get("export") is not None:
        return new_dataset(str(request.json["export"]))
    kind = request.json.get("format")
    if kind not in {"csv", "xlsx"}:
        return fail("BAD_REQUEST", 400)
    try:
        wanted = query()
    except ValueError as error:
        return fail("BAD_REQUEST", 400, str(error))
    source = request.json["db"]
    title = re.sub(r"[^A-Za-z0-9_-]+", "-", wanted.get("table") or "sql")
    name = f"{source}-{title}-{time.strftime('%Y%m%d-%H%M%S')}.{kind}"
    about = {"name": name, "db": source, "table": wanted.get("table") or "", "sql": (wanted.get("sql") or "")[:300]}
    return jsonify(jobs.start_file({**wanted, "format": kind}, about)), 202


@master_bp.post("/files/<job_id>/remove")
def remove(job_id: str):
    if not jobs.ID.fullmatch(job_id):
        return fail("BAD_REQUEST", 400)
    jobs.remove_file(job_id)
    return jsonify({"files": jobs.files()})


@master_bp.get("/files/<job_id>/download")
def download(job_id: str):
    path = jobs.file_path(job_id) if jobs.ID.fullmatch(job_id) else None
    if path is None:
        return fail("NOT_FOUND", 404)
    name = jobs.file_status(job_id)["name"]
    kind = {".csv": "text/csv", ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            ".zip": "application/zip"}.get(name[name.rfind("."):], "application/octet-stream")
    return send_file(path, mimetype=kind, as_attachment=True, download_name=name)
