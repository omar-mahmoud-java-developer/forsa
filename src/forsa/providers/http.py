# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Omar Qenawy
"""One polite HTTP helper for every API source: public URLs only, verified TLS, size cap, retries on 429/5xx,
and human-readable errors (SourceError) instead of stack traces."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from typing import Any

from .. import __version__
from ..reach.web import open_public, public_url

UA = f"forsa/{__version__} (+https://github.com/omar-mahmoud-java-developer/forsa; self-hosted job search)"
MAX_BYTES = 8 * 1024 * 1024
# A fetcher takes (url, data, headers) and returns the body. Tests inject one that returns recorded responses.
Fetch = Callable[[str, bytes | None, dict[str, str]], bytes]


class SourceError(RuntimeError):
    """A source failed in a way the user can understand and fix. `fix` says what to do."""

    def __init__(self, message: str, fix: str = "", status: int | None = None):
        super().__init__(message)
        self.fix = fix
        self.status = status

    def __str__(self) -> str:
        return f"{self.args[0]}" + (f" -> {self.fix}" if self.fix else "")


def _real_fetch(url: str, data: bytes | None, headers: dict[str, str]) -> bytes:
    req = urllib.request.Request(public_url(url), data=data, headers=headers, method="POST" if data else "GET")
    with open_public(req, timeout=40) as r:
        body = r.read(MAX_BYTES + 1)
    if len(body) > MAX_BYTES:
        raise SourceError("response too large", "lower the result limit for this source")
    return body


def explain(status: int, source: str) -> SourceError:
    if status in (401, 403):
        return SourceError(f"{source}: access refused (HTTP {status})",
                           "check the API key in .env, or the source blocked automated access; try again later", status)
    if status == 402:
        return SourceError(f"{source}: payment required (HTTP 402): the free credit is used up",
                           "wait for the monthly reset or disable this source in sources.enabled", status)
    if status == 404:
        return SourceError(f"{source}: not found (HTTP 404)", "check the board/company name in sources.options", status)
    if status == 429:
        return SourceError(f"{source}: rate limited (HTTP 429)", "run less often; the next run will retry", status)
    return SourceError(f"{source}: server error (HTTP {status})", "temporary; the next run will retry", status)


def get(url: str, source: str, params: dict[str, Any] | None = None, *, data: Any = None,
        headers: dict[str, str] | None = None, fetch: Fetch | None = None, sleep: Callable[[float], None] = time.sleep,
        attempts: int = 3) -> bytes:
    if params:
        query = urllib.parse.urlencode({k: v for k, v in params.items() if v not in (None, "")})
        url = f"{url}{'&' if '?' in url else '?'}{query}"
    hdrs = {"User-Agent": UA, "Accept": "application/json", **(headers or {})}
    body = None
    if data is not None:
        body = json.dumps(data).encode()
        hdrs["Content-Type"] = "application/json"
    f = fetch or _real_fetch
    delay = 3.0
    for i in range(attempts):
        try:
            return f(url, body, hdrs)
        except urllib.error.HTTPError as ex:
            err = explain(ex.code, source)
            if ex.code not in (429, 500, 502, 503, 504) or i == attempts - 1:
                raise err from None
        except urllib.error.URLError as ex:
            if i == attempts - 1:
                raise SourceError(f"{source}: network problem ({ex.reason})",
                                  "check your internet connection or proxy") from None
        except TimeoutError:
            if i == attempts - 1:
                raise SourceError(f"{source}: timed out", "the site is slow; the next run will retry") from None
        sleep(delay)
        delay *= 3
    raise AssertionError("unreachable")


def get_json(url: str, source: str, params: dict[str, Any] | None = None, **kw) -> Any:
    raw = get(url, source, params, **kw)
    try:
        return json.loads(raw.decode("utf-8", "replace"))
    except json.JSONDecodeError:
        raise SourceError(f"{source}: the answer was not JSON (the API may have changed)",
                          "update forsa; if it persists, open an issue") from None
