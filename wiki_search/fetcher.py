"""Stdlib HTTP fetch with rate limit, retries, and bounded redirects."""

from __future__ import annotations

import dataclasses
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Optional, Tuple

USER_AGENT = "WikiCrawler/1.0 (educational; local; +https://en.wikipedia.org/wiki/Wikipedia:User-Agent_policy)"


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


@dataclasses.dataclass
class FetchResult:
    body: Optional[bytes]
    final_url: str
    status: int
    error: Optional[str] = None


def _open_no_redirect():
    return urllib.request.build_opener(_NoRedirect())


def fetch_url(
    url: str,
    *,
    timeout_s: float = 10.0,
    max_redirects: int = 5,
) -> FetchResult:
    opener = _open_no_redirect()
    current = url
    redirect_chain: set[str] = set()
    for _ in range(max_redirects + 1):
        req = urllib.request.Request(
            current,
            headers={"User-Agent": USER_AGENT},
            method="GET",
        )
        try:
            with opener.open(req, timeout=timeout_s) as resp:
                data = resp.read()
                return FetchResult(body=data, final_url=resp.geturl(), status=resp.getcode() or 200)
        except urllib.error.HTTPError as e:
            code = e.code
            if code in (301, 302, 303, 307, 308) and _ < max_redirects:
                loc = e.headers.get("Location")
                if not loc:
                    return FetchResult(None, current, code, "redirect without Location")
                nxt = urllib.parse.urljoin(current, loc)
                if nxt in redirect_chain:
                    return FetchResult(None, current, code, "redirect loop")
                redirect_chain.add(nxt)
                current = nxt
                continue
            return FetchResult(None, current, code, str(e))
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            return FetchResult(None, current, 0, str(e))
    return FetchResult(None, current, 0, "too many redirects")


@dataclasses.dataclass
class RateLimiter:
    min_interval_s: float

    def __post_init__(self):
        self._last = 0.0

    def wait_turn(self) -> None:
        now = time.monotonic()
        wait = self._last + self.min_interval_s - now
        if wait > 0:
            time.sleep(wait)
        self._last = time.monotonic()


class HTTPFetcher:
    def __init__(self, max_rps: float, timeout_s: float, max_redirects: int, max_retries: int):
        self._limiter = RateLimiter(1.0 / max_rps if max_rps > 0 else 0.0)
        self._timeout = timeout_s
        self._max_redirects = max_redirects
        self._max_retries = max_retries

    def fetch(self, url: str) -> FetchResult:
        backoffs = (0.5, 1.0, 2.0)
        last = FetchResult(None, url, 0, "no attempts")
        for attempt in range(self._max_retries + 1):
            self._limiter.wait_turn()
            last = fetch_url(url, timeout_s=self._timeout, max_redirects=self._max_redirects)
            if last.body is not None and last.status == 200:
                return last
            # Retry on timeout/network/5xx/429
            retryable = last.status in (0, 429) or (500 <= last.status < 600)
            if not retryable and last.status != 0:
                return last
            if attempt < self._max_retries:
                time.sleep(backoffs[min(attempt, len(backoffs) - 1)])
        return last
