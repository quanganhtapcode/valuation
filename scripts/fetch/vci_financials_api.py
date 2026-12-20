"""HTTP client for the Vietcap IQ financial statement endpoints."""

from __future__ import annotations

import random
import threading
import time
import urllib.parse
from typing import Any
import requests



SECTIONS = ("BALANCE_SHEET", "INCOME_STATEMENT", "CASH_FLOW", "NOTE")


SEARCH_BAR_URL = "https://iq.vietcap.com.vn/api/iq-insight-service/v2/company/search-bar?language=1"


V1_COMPANY_BASE = "https://iq.vietcap.com.vn/api/iq-insight-service/v1/company"


DEVICE_ID = "".join(f"{random.randrange(256):02x}" for _ in range(12))


HTTP_LOCK = threading.Lock()


REQUEST_DELAY_S = 0.0


REQUEST_RETRIES = 3


REQUEST_TIMEOUT_S = 20


REQUEST_DEADLINE: float | None = None




def request_headers() -> dict[str, str]:
    return {
        "accept": "application/json",
        "accept-language": "en-US,en;q=0.9,vi;q=0.8",
        "cache-control": "no-cache",
        "pragma": "no-cache",
        "origin": "https://trading.vietcap.com.vn",
        "referer": "https://trading.vietcap.com.vn/",
        "user-agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/145.0.0.0 Safari/537.36"
        ),
        "sec-fetch-dest": "empty",
        "sec-fetch-mode": "cors",
        "sec-fetch-site": "same-site",
        "sec-ch-ua": '"Not:A-Brand";v="99", "Google Chrome";v="145", "Chromium";v="145"',
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": '"Windows"',
        # Often optional for these endpoints, but aligned with VCI patterns.
        "device-id": DEVICE_ID,
        "connection": "keep-alive",
    }




def build_opener() -> requests.Session:
    return requests.Session()




_next_start = 0.0




def reserve_request(timeout: float) -> float:
    """Space request starts across workers and retries, including queue time in the budget."""
    global _next_start
    with HTTP_LOCK:
        now = time.monotonic()
        wait = max(0.0, _next_start - now)
        if REQUEST_DEADLINE is not None and now + wait >= REQUEST_DEADLINE:
            raise TimeoutError("Financial ingestion time budget exhausted")
        if wait:
            time.sleep(wait)
        now = time.monotonic()
        _next_start = now + REQUEST_DELAY_S
        if REQUEST_DEADLINE is not None:
            timeout = min(timeout, REQUEST_DEADLINE - now)
            if timeout <= 0:
                raise TimeoutError("Financial ingestion time budget exhausted")
        return timeout




def request_json(
    opener: requests.Session,
    url: str,
    *,
    timeout_s: int | None = None,
    retries: int | None = None,
    backoff_base_s: float = 0.8,
) -> dict[str, Any]:
    timeout_s = REQUEST_TIMEOUT_S if timeout_s is None else timeout_s
    retries = REQUEST_RETRIES if retries is None else retries
    headers = request_headers()
    last_err: Exception | None = None
    for attempt in range(retries + 1):
        try:
            timeout = reserve_request(timeout_s)
            with opener.get(url, headers=headers, timeout=timeout) as response:
                response.raise_for_status()
                body = response.json()
            if not isinstance(body, dict):
                raise ValueError(f"Unexpected response type from {url}: {type(body).__name__}")
            if body.get("successful") is False or body.get("status") not in (None, 200, "200"):
                raise ValueError(f"Unsuccessful financial response from {url}")
            return body
        except requests.HTTPError as e:
            last_err = e
            if e.response.status_code not in (429, 500, 502, 503, 504) or attempt >= retries:
                raise
        except (requests.RequestException, OSError, ValueError) as e:
            last_err = e
            if attempt >= retries:
                raise
        delay = backoff_base_s * (2**attempt) + random.random() * 0.2
        if REQUEST_DEADLINE is not None:
            delay = min(delay, max(0, REQUEST_DEADLINE - time.monotonic()))
        time.sleep(delay)
    if last_err:
        raise last_err
    raise RuntimeError(f"Unexpected request loop fallthrough for {url}")




def include_symbol(item: dict[str, Any], universe: str, allowed_floors: set[str]) -> bool:
    floor = str(item.get("floor") or "").upper()
    is_index = bool(item.get("isIndex") or item.get("index"))
    com_type = str(item.get("comTypeCode") or "").upper()
    listed = floor in {"HOSE", "HNX", "UPCOM"} and floor in allowed_floors

    if universe == "all":
        return floor in allowed_floors
    if universe == "listed":
        return listed
    if universe == "listed-non-index":
        return listed and not is_index
    # universe == "equity" (default): only stock-like instruments, no index/fund.
    return listed and not is_index and com_type in {"CT", "NH", "CK", "BH"}




def collect_symbols(
    opener: requests.Session,
    universe: str,
    allowed_floors: set[str],
) -> tuple[list[str], list[dict[str, Any]]]:
    body = request_json(opener, SEARCH_BAR_URL)
    data = body.get("data")
    if not isinstance(data, list):
        raise RuntimeError("search-bar response missing data[]")
    symbols: list[str] = []
    kept_meta: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in data:
        if not isinstance(item, dict):
            continue
        if not include_symbol(item, universe, allowed_floors):
            continue
        code = str(item.get("code") or "").strip().upper()
        if not code or code in seen:
            continue
        seen.add(code)
        symbols.append(code)
        kept_meta.append(item)
    return symbols, kept_meta




def fetch_metrics(opener: requests.Session, symbol: str) -> dict[str, list[dict[str, Any]]]:
    symbol_q = urllib.parse.quote(symbol.upper(), safe="")
    url = f"{V1_COMPANY_BASE}/{symbol_q}/financial-statement/metrics"
    body = request_json(opener, url)
    data = body.get("data")
    if not isinstance(data, dict):
        raise RuntimeError(f"metrics invalid for {symbol}")
    out: dict[str, list[dict[str, Any]]] = {}
    for section in SECTIONS:
        arr = data.get(section)
        out[section] = arr if isinstance(arr, list) else []
    return out




def fetch_section(
    opener: requests.Session,
    symbol: str,
    section: str,
) -> dict[str, list[dict[str, Any]]]:
    symbol_q = urllib.parse.quote(symbol.upper(), safe="")
    url = f"{V1_COMPANY_BASE}/{symbol_q}/financial-statement?section={section}"
    body = request_json(opener, url)
    data = body.get("data")
    if not isinstance(data, dict):
        raise ValueError(f"Invalid {section} response for {symbol}")
    years = data.get("years")
    quarters = data.get("quarters")
    if not isinstance(years, list) or not isinstance(quarters, list):
        raise ValueError(f"Invalid {section} periods for {symbol}")
    if any(not isinstance(row, dict) for row in years + quarters):
        raise ValueError(f"Invalid {section} rows for {symbol}")
    return {
        "years": years if isinstance(years, list) else [],
        "quarters": quarters if isinstance(quarters, list) else [],
    }




def fetch_symbol_all_sections(
    symbol: str,
) -> dict[str, dict[str, list[dict[str, Any]]]]:
    # Pool connections across all four sections without sharing cookies across threads.
    with build_opener() as opener:
        return {section: fetch_section(opener, symbol, section) for section in SECTIONS}
