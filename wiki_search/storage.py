"""Shard paths and atomic JSON read/write with retries (search-while-indexing)."""

from __future__ import annotations

import json
import os
import tempfile
import time
from typing import Any, Dict, Optional

ShardDict = Dict[str, Any]


def shard_filename_for_term(term: str) -> str:
    if not term:
        return "other.data"
    c = term[0]
    if "a" <= c <= "z":
        return f"{c}.data"
    return "other.data"


def shard_path(db_root: str, term: str) -> str:
    return os.path.join(db_root, shard_filename_for_term(term))


def ensure_db_dir(db_root: str) -> None:
    os.makedirs(db_root, exist_ok=True)


def load_json_retry(path: str, attempts: int = 5, base_sleep_s: float = 0.02) -> ShardDict:
    last_err: Optional[Exception] = None
    for i in range(attempts):
        try:
            if not os.path.isfile(path):
                return {}
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError, PermissionError) as e:
            last_err = e
            time.sleep(base_sleep_s * (i + 1))
    if last_err:
        raise last_err
    return {}


def save_shard_atomic(db_root: str, term: str, data: ShardDict) -> None:
    ensure_db_dir(db_root)
    final_path = shard_path(db_root, term)
    fd, tmp = tempfile.mkstemp(
        prefix=".shard_", suffix=".tmp", dir=db_root, text=True
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, final_path)
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


def merge_posting(
    shard: ShardDict,
    term: str,
    url: str,
    frequency: int,
    origin: str,
    depth: int,
) -> None:
    if term not in shard:
        shard[term] = {}
    postings = shard[term]
    if url in postings:
        prev = postings[url]
        postings[url] = {
            "frequency": int(prev.get("frequency", 0)) + int(frequency),
            "origin": prev.get("origin", origin),
            "depth": int(prev.get("depth", depth)),
        }
    else:
        postings[url] = {
            "frequency": int(frequency),
            "origin": origin,
            "depth": int(depth),
        }
