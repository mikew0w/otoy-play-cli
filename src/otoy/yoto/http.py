"""Minimal JSON-over-HTTP helper on the standard library (keeps dependencies to Pillow + numpy)."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from urllib.parse import urlencode


class ApiError(RuntimeError):
    pass


def request_json(method: str, url: str, *, params: dict | None = None, headers: dict | None = None,
                 body: bytes | None = None, json_body: object = None, form: dict | None = None,
                 timeout: float = 120) -> dict:
    headers = dict(headers or {})
    if params:
        url += ("&" if "?" in url else "?") + urlencode(params)
    if json_body is not None:
        body = json.dumps(json_body).encode()
        headers["Content-Type"] = "application/json"
    elif form is not None:
        body = urlencode(form).encode()
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    headers.setdefault("Accept", "application/json")
    req = urllib.request.Request(url, data=body, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:500]
        raise ApiError(f"{method} {url.split('?')[0]} -> {e.code}: {detail}") from None
    return json.loads(raw) if raw.strip() else {}
