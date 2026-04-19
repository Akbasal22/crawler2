"""Cross-process live metrics for `status` while a crawl runs."""

from __future__ import annotations

import json
import os
import time
from typing import Any, Dict, Optional


def live_path(db_root: str) -> str:
    return os.path.join(db_root, "live_status.json")


def write_live_status(db_root: str, payload: Dict[str, Any]) -> None:
    os.makedirs(db_root, exist_ok=True)
    path = live_path(db_root)
    tmp = path + ".tmp"
    body = dict(payload)
    body["updated_monotonic"] = time.monotonic()
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(body, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def read_live_status(db_root: str) -> Optional[Dict[str, Any]]:
    path = live_path(db_root)
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return None
