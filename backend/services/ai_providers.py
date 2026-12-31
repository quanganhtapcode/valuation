from __future__ import annotations

import json
import logging
import os
import re
import urllib.error
import urllib.request
from typing import Any

logger = logging.getLogger(__name__)

# Fallback chain: try models in order until one succeeds.
#
# AI_PROVIDER_ORDER controls provider order:
#   groq,openrouter,gemma -> prefer Groq, then OpenRouter and Gemini
#   openrouter,gemma      -> prefer OpenRouter free models, then Gemini
_MODEL_CHAIN = [
    m.strip()
    for m in os.environ.get("GEMMA_MODEL_CHAIN", "gemma-4-31b-it,gemma-4-26b-a4b-it").split(",")
    if m.strip()
]
_OPENROUTER_MODEL_CHAIN = [
    m.strip()
    for m in os.environ.get(
        "OPENROUTER_MODEL_CHAIN",
        os.environ.get(
            "OPENROUTER_MODEL",
            "openrouter/free,google/gemma-4-31b-it:free,google/gemma-4-26b-a4b-it:free,openai/gpt-oss-120b:free",
        ),
    ).split(",")
    if m.strip()
]
_GROQ_MODEL_CHAIN = [
    m.strip()
    for m in os.environ.get(
        "GROQ_MODEL_CHAIN",
        "openai/gpt-oss-120b,qwen/qwen3.8-27b,openai/gpt-oss-20b",
    ).split(",")
    if m.strip()
]
_PROVIDER_ORDER = [
    p.strip().lower()
    for p in os.environ.get("AI_PROVIDER_ORDER", "openrouter,gemma").split(",")
    if p.strip()
]
_GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
_OPENROUTER_API_BASE = "https://openrouter.ai/api/v1/chat/completions"
_GROQ_API_BASE = "https://api.groq.com/openai/v1/chat/completions"
_TIMEOUT = 90
_QUOTA_EXCEEDED = {429}   # permanently skip model this run
_TRANSIENT_ERRORS = {500, 502, 503}  # retry with backoff before moving to next model


class RateLimitError(RuntimeError):
    """A temporary provider rate limit with a provider-supplied retry delay."""

    def __init__(self, retry_after_seconds: float, detail: str) -> None:
        super().__init__(detail)
        self.retry_after_seconds = retry_after_seconds


class ProvidersUnavailableError(RuntimeError):
    """Every configured model is unavailable for the current batch run."""


def _api_key() -> str:
    key = os.environ.get("GEMMA_API_KEY", "")
    if not key:
        raise RuntimeError("GEMMA_API_KEY not set")
    return key


def _openrouter_api_key() -> str:
    key = os.environ.get("OPENROUTER_API_KEY", "")
    if not key:
        raise RuntimeError("OPENROUTER_API_KEY not set")
    return key


def _groq_api_key() -> str:
    key = os.environ.get("GROQ_API_KEY", "")
    if not key:
        raise RuntimeError("GROQ_API_KEY not set")
    return key


def _call_gemma_model(model: str, prompt: str) -> str:
    url = f"{_GEMINI_API_BASE}/{model}:generateContent?key={_api_key()}"
    body = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "maxOutputTokens": 2400,
            "temperature": 0.3,
            "responseMimeType": "application/json",
        },
    }).encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=_TIMEOUT) as resp:
        data: Any = json.loads(resp.read())
    parts = data["candidates"][0]["content"]["parts"]
    texts = [p["text"] for p in parts if not p.get("thought")]
    return "\n".join(texts).strip()


def _call_openrouter_model(model: str, prompt: str) -> str:
    headers = {
        "Authorization": f"Bearer {_openrouter_api_key()}",
        "Content-Type": "application/json",
        "HTTP-Referer": os.environ.get("OPENROUTER_SITE_URL", "https://stock.quanganh.org"),
        "X-Title": os.environ.get("OPENROUTER_APP_NAME", "Vietnam Stock Valuation"),
    }
    body = json.dumps({
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": "Bạn là chuyên gia phân tích chứng khoán Việt Nam. Chỉ trả về JSON hợp lệ khi được yêu cầu.",
            },
            {"role": "user", "content": prompt},
        ],
        "max_tokens": 2400,
        "temperature": 0.3,
        "response_format": {"type": "json_object"},
    }).encode()
    req = urllib.request.Request(_OPENROUTER_API_BASE, data=body, headers=headers)
    with urllib.request.urlopen(req, timeout=_TIMEOUT) as resp:
        data: Any = json.loads(resp.read())
    content = data["choices"][0].get("message", {}).get("content")
    if not content:
        model_used = data.get("model") or model
        raise RuntimeError(f"OpenRouter returned empty content for {model_used}")
    return content.strip()


def _call_groq_model(model: str, prompt: str) -> str:
    """Call Groq's OpenAI-compatible Chat Completions endpoint."""
    headers = {
        "Authorization": f"Bearer {_groq_api_key()}",
        "Content-Type": "application/json",
        # Groq's Cloudflare edge rejects urllib's default user agent (403/1010).
        "User-Agent": os.environ.get("GROQ_USER_AGENT", "VietnamStockValuation/1.0"),
    }
    body = json.dumps({
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": "Bạn là chuyên gia phân tích chứng khoán Việt Nam. Chỉ trả về JSON hợp lệ khi được yêu cầu.",
            },
            {"role": "user", "content": prompt},
        ],
        "max_tokens": int(os.environ.get("GROQ_MAX_TOKENS", "3200")),
        "temperature": 0.3,
        "response_format": {"type": "json_object"},
    }).encode()
    req = urllib.request.Request(_GROQ_API_BASE, data=body, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=_TIMEOUT) as resp:
            data: Any = json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace").strip()
        logger.warning("Groq model %s HTTP %s: %s", model, exc.code, detail[:500])
        if exc.code == 429:
            duration = re.search(r"try again in\s+([\d.\sA-Za-z]+)", detail, re.I)
            parts = re.findall(r"(\d+(?:\.\d+)?)\s*(ms|s|m|h)", duration.group(1), re.I) if duration else []
            multiplier = {"ms": 0.001, "s": 1.0, "m": 60.0, "h": 3600.0}
            retry_after = sum(float(value) * multiplier[unit.lower()] for value, unit in parts)
            # Retry short rolling-window limits. Long daily limits are skipped
            # for this batch instead of failing every remaining ticker.
            if retry_after and retry_after <= 120:
                raise RateLimitError(max(retry_after + 1.0, 2.0), detail[:500]) from exc
        raise
    content = data["choices"][0].get("message", {}).get("content")
    if not content:
        raise RuntimeError(f"Groq returned empty content for {model}")
    return content.strip()


_unavailable_models: set[str] = set()  # 429 = skip for entire run


_TRANSIENT_BACKOFF = [10, 30]  # seconds to wait before attempt 2 and 3 per model


def _provider_models(provider: str) -> list[str]:
    if provider == "gemma":
        return _MODEL_CHAIN if os.environ.get("GEMMA_API_KEY") else []
    if provider == "openrouter":
        return _OPENROUTER_MODEL_CHAIN if os.environ.get("OPENROUTER_API_KEY") else []
    if provider == "groq":
        return _GROQ_MODEL_CHAIN if os.environ.get("GROQ_API_KEY") else []
    return []


def _call_provider_model(provider: str, model: str, prompt: str) -> str:
    if provider == "gemma":
        return _call_gemma_model(model, prompt)
    if provider == "openrouter":
        return _call_openrouter_model(model, prompt)
    if provider == "groq":
        return _call_groq_model(model, prompt)
    raise RuntimeError(f"Unknown AI provider: {provider}")


def generate(prompt: str, *, groq_models: tuple[str, ...] = ()) -> tuple[str, str]:
    """Try each model in the fallback chain. Returns (response_text, model_used).

    - short 429 limits: wait for the provider-supplied retry window.
    - long 429 limits: skip that model for the rest of this run.
    - 500/502/503: transient, retry up to 2 times with 10s/30s backoff per model.
    """
    import time
    last_err: Exception | None = None

    def models(provider: str) -> list[str]:
        configured = _provider_models(provider)
        if provider == "groq" and configured and groq_models:
            return list(groq_models)
        return configured

    for provider in _PROVIDER_ORDER:
        for model in models(provider):
            model_key = f"{provider}:{model}"
            if model_key in _unavailable_models:
                continue
            for attempt in range(3):  # up to 3 attempts per model
                try:
                    result = _call_provider_model(provider, model, prompt)
                    if provider != _PROVIDER_ORDER[0] or model != models(provider)[0]:
                        logger.info(f"Used fallback AI model: {model_key}")
                    return result, model_key
                except RateLimitError as e:
                    if attempt < 2:
                        logger.warning(
                            "Model %s rate limited; retrying in %.1fs",
                            model_key,
                            e.retry_after_seconds,
                        )
                        time.sleep(e.retry_after_seconds)
                        last_err = e
                        continue
                    last_err = e
                    break
                except urllib.error.HTTPError as e:
                    if e.code in _QUOTA_EXCEEDED or e.code == 404:
                        logger.warning("Model %s unavailable (HTTP %s), skipping for this run", model_key, e.code)
                        _unavailable_models.add(model_key)
                        break
                    if e.code in _TRANSIENT_ERRORS and attempt < 2:
                        wait = _TRANSIENT_BACKOFF[attempt]
                        logger.warning(f"Model {model_key} HTTP {e.code} (attempt {attempt+1}), retrying in {wait}s")
                        time.sleep(wait)
                        last_err = e
                        continue
                    last_err = e
                    break
                except Exception as e:
                    last_err = e
                    break

    remaining_models = [
        f"{provider}:{model}"
        for provider in _PROVIDER_ORDER
        for model in models(provider)
        if f"{provider}:{model}" not in _unavailable_models
    ]
    if not remaining_models:
        raise ProvidersUnavailableError("No configured AI models remain available for this batch")
    raise RuntimeError(f"All models exhausted. Last error: {last_err}")
