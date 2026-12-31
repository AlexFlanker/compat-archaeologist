"""Asks SubQ's long-context chat model (subq-preview) for a structured answer over a very large prompt.

Measured 2026-11-08 (docs/SUBQ_MODEL_EVAL.md): about 80K input tokens per second, 30/30 needle retrieval
up to 3M tokens with reasoning_effort "low"; "none" drops answers, so it is never used here. The key's
per-minute token limit sits between 3.5M and 3.9M, so one request is kept under 3M tokens.
"""

from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime, timezone

import requests

from archaeologist.config import LOGS_DIR, env

URL = "https://api.subq.ai/v1/chat/completions"
DEFAULT_MODEL = "subq-preview"
REASONING_EFFORT = "low"


class SubQUnavailable(Exception):
    """SubQ can't answer right now: no key, model not enabled, rate limited, or a bad response."""


def is_configured() -> bool:
    return bool(env("SUBQ_API_KEY"))


def model_name() -> str:
    return env("SUBQ_LONGCTX_MODEL", DEFAULT_MODEL)


def _record(entry: dict) -> None:
    LOGS_DIR.mkdir(exist_ok=True)
    with (LOGS_DIR / "subq_calls.jsonl").open("a") as handle:
        handle.write(json.dumps(entry) + "\n")
    if entry["status"] == "ok":
        print(f"  [subq] {entry['model']} · {entry['purpose']} · {entry['latency_s']}s · {entry['input_tokens']}→{entry['output_tokens']} tok "
              f"({entry['cached_tokens']} cached)", flush=True)
    else:
        print(f"  [subq] {entry['model']} · {entry['purpose']} · {entry['status']}", flush=True)


def structured(*, purpose: str, system: str, user: str, schema: dict, schema_name: str, max_tokens: int = 4000, timeout_s: float = 180) -> dict:
    """Returns the parsed JSON object for one structured completion, or raises SubQUnavailable."""
    key = env("SUBQ_API_KEY")
    if not key:
        raise SubQUnavailable("SUBQ_API_KEY is not set")
    model = model_name()
    body = {
        "model": model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "max_tokens": max_tokens,
        "reasoning_effort": REASONING_EFFORT,
        "temperature": 0,
        "response_format": {"type": "json_schema", "json_schema": {"name": schema_name, "schema": schema}},
        "store": False,
    }
    entry = {
        "at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "purpose": purpose, "model": model,
        "prompt_sha256_16": hashlib.sha256((system + user).encode()).hexdigest()[:16], "prompt_chars": len(system) + len(user),
    }
    started = time.perf_counter()
    try:
        response = requests.post(URL, json=body, headers={"Authorization": f"Bearer {key}"}, timeout=timeout_s)
    except requests.RequestException as exc:
        _record({**entry, "status": type(exc).__name__, "latency_s": round(time.perf_counter() - started, 2)})
        raise SubQUnavailable(f"request failed: {type(exc).__name__}") from exc
    entry["latency_s"] = round(time.perf_counter() - started, 2)
    if response.status_code != 200:
        _record({**entry, "status": f"http_{response.status_code}"})
        raise SubQUnavailable(f"SubQ returned {response.status_code}")
    payload = response.json()
    usage = payload.get("usage") or {}
    content = ((payload.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
    try:
        parsed = json.loads(content)
    except json.JSONDecodeError as exc:
        _record({**entry, "status": "invalid_json"})
        raise SubQUnavailable("SubQ returned invalid JSON") from exc
    _record({**entry, "status": "ok", "input_tokens": usage.get("prompt_tokens"), "output_tokens": usage.get("completion_tokens"),
             "cached_tokens": (usage.get("prompt_tokens_details") or {}).get("cached_tokens")})
    return parsed
