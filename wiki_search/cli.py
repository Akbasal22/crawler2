"""CLI: index, search, status."""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import List, Optional

from wiki_search.config import CrawlLimits, db_dir
from wiki_search.crawler import run_crawl
from wiki_search import live_status
from wiki_search.state import load_state, state_path
from wiki_search.search_engine import search as run_search


def _cmd_index(args: argparse.Namespace) -> int:
    root = db_dir(args.db)
    limits = CrawlLimits(
        max_queue_depth=args.max_queue_depth,
        max_rps=args.max_rps,
        max_pages=args.max_pages,
    )
    try:
        run_crawl(
            args.origin,
            args.depth,
            db_root=root,
            limits=limits,
            resume=args.resume,
            force_lock=args.force,
        )
    except (RuntimeError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 1
    return 0


def _cmd_search(args: argparse.Namespace) -> int:
    root = db_dir(args.db)
    results = run_search(root, " ".join(args.query))
    for url, origin, depth in results:
        print(f"{depth}\t{origin}\t{url}")
    return 0


def _cmd_status(args: argparse.Namespace) -> int:
    root = db_dir(args.db)
    live = live_status.read_live_status(root)
    st_path = state_path(root)
    st = load_state(root) if os.path.isfile(st_path) else None
    lock_path = os.path.join(root, "crawl.lock")
    report = {
        "db": root,
        "crawl_lock_present": os.path.isfile(lock_path),
        "live_status": live,
        "checkpoint": None
        if st is None
        else {
            "origin": st.origin,
            "k": st.k,
            "frontier_size": len(st.frontier),
            "pages_indexed": st.pages_indexed,
            "visited_count": len(st.visited),
            "failed_count": len(st.failed),
        },
    }
    print(json.dumps(report, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="wiki_search", description="Wikipedia wiki crawler + local search")
    p.add_argument("--db", default=None, help="Database directory (default ./db)")

    sub = p.add_subparsers(dest="command", required=True)

    pi = sub.add_parser("index", help="Run BFS crawl from origin to depth k")
    pi.add_argument("origin", help="https://en.wikipedia.org/wiki/... seed URL")
    pi.add_argument("depth", type=int, help="Maximum link depth from origin")
    pi.add_argument("--resume", action="store_true", help="Resume from db/crawl_state.json")
    pi.add_argument("--force", action="store_true", help="Override stale crawl.lock")
    pi.add_argument("--max-queue-depth", type=int, default=10_000, dest="max_queue_depth")
    pi.add_argument("--max-rps", type=float, default=5.0, dest="max_rps")
    pi.add_argument("--max-pages", type=int, default=None, dest="max_pages")
    pi.set_defaults(func=_cmd_index)

    ps = sub.add_parser("search", help="AND search over indexed shards")
    ps.add_argument("query", nargs="+", help="Query words")
    ps.set_defaults(func=_cmd_search)

    pt = sub.add_parser("status", help="Queue depth, back pressure, checkpoint summary")
    pt.set_defaults(func=_cmd_status)

    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args))
