"""Persistent crawl checkpoint (db/crawl_state.json)."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from typing import Deque, List, Optional, Set, Tuple

Task = Tuple[str, str, int, int]  # url, origin, depth, url_attempts


@dataclass
class CrawlState:
    schema_version: int = 1
    origin: str = ""
    k: int = 0
    frontier: List[List] = field(default_factory=list)  # serialized Task
    discovered: List[str] = field(default_factory=list)
    visited: List[str] = field(default_factory=list)
    failed: List[str] = field(default_factory=list)
    pages_indexed: int = 0

    def frontier_deque(self) -> Deque[Task]:
        from collections import deque

        d: Deque[Task] = deque()
        for row in self.frontier:
            u, o, depth, att = row[0], row[1], row[2], row[3] if len(row) > 3 else 0
            d.append((u, o, int(depth), int(att)))
        return d

    @staticmethod
    def from_deque(
        dq: Deque[Task],
        *,
        origin: str,
        k: int,
        discovered: Set[str],
        visited: Set[str],
        failed: Set[str],
        pages_indexed: int,
    ) -> "CrawlState":
        return CrawlState(
            origin=origin,
            k=k,
            frontier=[[t[0], t[1], t[2], t[3]] for t in dq],
            discovered=sorted(discovered),
            visited=sorted(visited),
            failed=sorted(failed),
            pages_indexed=pages_indexed,
        )


def state_path(db_root: str) -> str:
    return os.path.join(db_root, "crawl_state.json")


def load_state(db_root: str) -> Optional[CrawlState]:
    p = state_path(db_root)
    if not os.path.isfile(p):
        return None
    with open(p, "r", encoding="utf-8") as f:
        raw = json.load(f)
    return CrawlState(
        schema_version=int(raw.get("schema_version", 1)),
        origin=raw.get("origin", ""),
        k=int(raw.get("k", 0)),
        frontier=raw.get("frontier", []),
        discovered=list(raw.get("discovered", [])),
        visited=list(raw.get("visited", [])),
        failed=list(raw.get("failed", [])),
        pages_indexed=int(raw.get("pages_indexed", 0)),
    )


def save_state(db_root: str, state: CrawlState) -> None:
    os.makedirs(db_root, exist_ok=True)
    p = state_path(db_root)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(asdict(state), f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, p)
