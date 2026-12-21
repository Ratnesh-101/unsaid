"""The one place that talks to a model provider (Gemini Interactions API)."""
import base64
import json
import math
import os
import re
import time

import httpx

URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
DEFAULT_MODEL = "gemini-3.5-flash-lite"
MAX_WAIT = 10


class NoKey(Exception):
    pass


class ModelError(Exception):
    pass


class Busy(ModelError):
    def __init__(self, retry_after: int):
        super().__init__(f"rate limited, retry in {retry_after} s")
        self.retry_after = retry_after


def _retry_delay(response):
    """Seconds the server asks us to wait, or None."""
    header = response.headers.get("retry-after", "")
    if header.isdigit():
        return int(header)
    found = re.search(r'"retryDelay"\s*:\s*"([\d.]+)s"|retry in ([\d.]+)\s*s', response.text, re.I)
    try:
        return float(found[1] or found[2]) if found else None
    except ValueError:
        return None


def complete_json(prompt: str, schema: dict, image_bytes: bytes | None = None,
                  mime: str | None = None) -> dict:
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise NoKey("GEMINI_API_KEY is not set")
    parts = [{"type": "text", "text": prompt}]
    if image_bytes is not None:
        parts.append({"type": "image", "mime_type": mime,
                      "data": base64.b64encode(image_bytes).decode("ascii")})
    body = {
        "model": os.environ.get("UNSAID_MODEL") or DEFAULT_MODEL,
        "input": parts,
        "response_format": {"type": "text", "mime_type": "application/json", "schema": schema},
        "store": False,
    }
    for attempt in range(3):
        try:
            response = httpx.post(URL, json=body, timeout=60,
                                  headers={"x-goog-api-key": key, "Api-Revision": "2026-05-20"})
        except (httpx.HTTPError, ValueError) as exc:
            raise ModelError(f"request failed: {type(exc).__name__}") from None
        if response.status_code not in (429, 500, 502, 503):
            break
        wait = 2 * (attempt + 1)
        if response.status_code == 429:
            asked = _retry_delay(response)
            if asked is not None:
                wait = asked
            if wait > MAX_WAIT or attempt == 2:
                raise Busy(max(1, math.ceil(asked if asked is not None else 60)))
        if attempt == 2:
            break
        time.sleep(wait)
    if response.status_code != 200:
        raise ModelError(f"provider returned HTTP {response.status_code}")
    try:
        data = response.json()
        if data["status"] != "completed":
            raise ModelError("model did not complete the request")
        text = "".join(
            part["text"]
            for step in data["steps"] if step["type"] == "model_output"
            for part in step["content"] if part["type"] == "text"
        )
        result = json.loads(text)
    except (ValueError, KeyError, TypeError, AttributeError):
        raise ModelError("unreadable model response") from None
    if not isinstance(result, dict):
        raise ModelError("model response is not an object")
    return result
