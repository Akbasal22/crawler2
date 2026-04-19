"""Single-writer crawl lock (db/crawl.lock)."""

from __future__ import annotations

import json
import os
from contextlib import contextmanager
from typing import Iterator


def lock_path(db_root: str) -> str:
    return os.path.join(db_root, "crawl.lock")


@contextmanager
def crawl_lock(db_root: str, *, force: bool = False) -> Iterator[None]:
    os.makedirs(db_root, exist_ok=True)
    path = lock_path(db_root)
    if os.path.isfile(path):
        if not force:
            try:
                with open(path, "r", encoding="utf-8") as f:
                    info = json.load(f)
                pid = info.get("pid")
            except (json.JSONDecodeError, OSError):
                pid = "?"
            raise RuntimeError(
                f"Crawl lock held (pid={pid}). Stop the other process or use --force."
            )
        try:
            os.remove(path)
        except OSError:
            pass
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"pid": os.getpid()}, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
    try:
        yield
    finally:
        try:
            if os.path.isfile(path):
                os.remove(path)
        except OSError:
            pass
