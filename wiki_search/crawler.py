"""BFS crawl loop: fetch → parse → index → checkpoint (single-threaded MVP)."""

from __future__ import annotations

import time
from collections import deque
from typing import Callable, Deque, Optional, Set, Tuple

from wiki_search import indexer, live_status
from wiki_search.backpressure import BackPressureController
from wiki_search.config import CrawlLimits, db_dir
from wiki_search.fetcher import HTTPFetcher
from wiki_search.html_extract import extract_text_and_links
from wiki_search.state import CrawlState, load_state, save_state
from wiki_search.tokenize import tokenize_document
from wiki_search.urls import is_wiki_article_url, normalize_wiki_url

Task = Tuple[str, str, int, int]  # url, origin, depth, url_attempts

MAX_URL_ATTEMPTS = 5


def _is_retryable_status(status: int) -> bool:
    """Return True for transient errors that are worth retrying.

    403 is intentionally excluded — it is a permanent rejection by the server
    and retrying will not help.
    """
    if status == 0:
        return True
    if status == 429 or status == 408:
        return True
    if 500 <= status < 600:
        return True
    return False


def run_crawl(
    origin: str,
    k: int,
    *,
    db_root: Optional[str] = None,
    limits: Optional[CrawlLimits] = None,
    resume: bool = False,
    force_lock: bool = False,
    on_progress: Optional[Callable[[dict], None]] = None,
) -> None:
    from wiki_search.lockfile import crawl_lock
    import wiki_search.storage as storage_mod

    root = db_dir(db_root)
    storage_mod.ensure_db_dir(root)
    lim = limits or CrawlLimits()
    bp = BackPressureController(lim.max_queue_depth, lim.max_pages)
    fetcher = HTTPFetcher(
        lim.max_rps, lim.request_timeout_s, lim.max_redirects, lim.max_fetch_retries
    )

    norm_origin = normalize_wiki_url(origin)
    if not is_wiki_article_url(norm_origin):
        raise ValueError(f"Origin must be a https://en.wikipedia.org/wiki/ URL, got {origin!r}")

    with crawl_lock(root, force=force_lock):
        frontier: Deque[Task] = deque()
        visited: Set[str] = set()
        failed: Set[str] = set()
        discovered: Set[str] = set()
        pages_indexed = 0

        loaded = False
        if resume:
            st = load_state(root)
            if st and st.origin == norm_origin and st.k == k:
                frontier = st.frontier_deque()
                discovered = set(st.discovered)
                visited = set(st.visited)
                failed = set(st.failed)
                pages_indexed = st.pages_indexed
                loaded = True

        if not loaded:
            discovered.add(norm_origin)
            frontier.append((norm_origin, norm_origin, 0, 0))

        last_checkpoint = time.monotonic()
        last_saved_pages = -1

        def checkpoint_if_needed() -> None:
            nonlocal last_checkpoint, last_saved_pages
            now = time.monotonic()
            due_pages = (
                pages_indexed > 0
                and pages_indexed % lim.checkpoint_pages == 0
                and pages_indexed != last_saved_pages
            )
            due_time = (now - last_checkpoint) >= lim.checkpoint_interval_s
            if due_pages or due_time:
                save_state(
                    root,
                    CrawlState.from_deque(
                        frontier,
                        origin=norm_origin,
                        k=k,
                        discovered=discovered,
                        visited=visited,
                        failed=failed,
                        pages_indexed=pages_indexed,
                    ),
                )
                last_checkpoint = now
                if due_pages:
                    last_saved_pages = pages_indexed

        try:
            while frontier:
                url, seed_origin, depth, url_attempts = frontier.popleft()
                if depth > k:
                    continue

                bp.refresh(len(frontier), pages_indexed)
                if bp.active == "max_pages":
                    break

                live_status.write_live_status(
                    root,
                    {
                        "running": True,
                        "queue_depth": len(frontier),
                        "pages_indexed": pages_indexed,
                        "active_back_pressure": bp.active,
                        "origin": norm_origin,
                        "k": k,
                        "current_url": url,
                    },
                )
                payload = {
                    "running": True,
                    "queue_depth": len(frontier),
                    "pages_indexed": pages_indexed,
                    "active_back_pressure": bp.active,
                }
                if on_progress:
                    on_progress(payload)

                res = fetcher.fetch(url)
                key = normalize_wiki_url(res.final_url)

                if res.body is None or res.status != 200:
                    if _is_retryable_status(res.status) and url_attempts + 1 < MAX_URL_ATTEMPTS:
                        frontier.append((url, seed_origin, depth, url_attempts + 1))
                    else:
                        failed.add(normalize_wiki_url(url))
                    checkpoint_if_needed()
                    continue

                if not is_wiki_article_url(key):
                    failed.add(key)
                    checkpoint_if_needed()
                    continue

                if key in visited:
                    checkpoint_if_needed()
                    continue

                try:
                    text, links = extract_text_and_links(res.body, res.final_url)
                except Exception:
                    failed.add(key)
                    checkpoint_if_needed()
                    continue

                freqs = tokenize_document(text)
                if freqs:
                    indexer.index_document(
                        root, url=key, origin=seed_origin, depth=depth, term_freqs=freqs
                    )

                visited.add(key)
                pages_indexed += 1

                if depth < k:
                    for link in links:
                        n = normalize_wiki_url(link)
                        if not is_wiki_article_url(n):
                            continue
                        if n in visited or n in failed or n in discovered:
                            continue
                        while not bp.can_enqueue(len(frontier), pages_indexed):
                            if bp.active == "max_pages":
                                break
                            time.sleep(0.05)
                            bp.refresh(len(frontier), pages_indexed)
                            live_status.write_live_status(
                                root,
                                {
                                    "running": True,
                                    "queue_depth": len(frontier),
                                    "pages_indexed": pages_indexed,
                                    "active_back_pressure": "queue",
                                    "origin": norm_origin,
                                    "k": k,
                                },
                            )
                        if bp.active == "max_pages":
                            break
                        discovered.add(n)
                        frontier.append((n, seed_origin, depth + 1, 0))
                    bp.refresh(len(frontier), pages_indexed)

                checkpoint_if_needed()
        finally:
            save_state(
                root,
                CrawlState.from_deque(
                    frontier,
                    origin=norm_origin,
                    k=k,
                    discovered=discovered,
                    visited=visited,
                    failed=failed,
                    pages_indexed=pages_indexed,
                ),
            )
            live_status.write_live_status(
                root,
                {
                    "running": False,
                    "queue_depth": len(frontier),
                    "pages_indexed": pages_indexed,
                    "active_back_pressure": None,
                    "origin": norm_origin,
                    "k": k,
                },
            )
