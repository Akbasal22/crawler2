"""Paths and default limits from decisions/final_architecture.md."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional

DEFAULT_DB_DIR = os.path.join(os.getcwd(), "db")


@dataclass
class CrawlLimits:
    max_queue_depth: int = 10_000
    max_rps: float = 5.0
    max_pages: Optional[int] = None  # None = no cap
    request_timeout_s: float = 10.0
    max_redirects: int = 5
    max_fetch_retries: int = 3
    checkpoint_pages: int = 100
    checkpoint_interval_s: float = 60.0


def db_dir(explicit: Optional[str] = None) -> str:
    return os.path.abspath(explicit or DEFAULT_DB_DIR)
