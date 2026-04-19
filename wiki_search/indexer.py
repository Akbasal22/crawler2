"""Merge per-page term frequencies into letter shards (atomic writes)."""

from __future__ import annotations

import os
from collections import defaultdict
from typing import Dict

from wiki_search import storage
from wiki_search.storage import merge_posting


def index_document(
    db_root: str,
    *,
    url: str,
    origin: str,
    depth: int,
    term_freqs: Dict[str, int],
) -> None:
    by_file: dict[str, list[tuple[str, int]]] = defaultdict(list)
    for term, freq in term_freqs.items():
        by_file[storage.shard_filename_for_term(term)].append((term, freq))

    for fname, pairs in by_file.items():
        path = os.path.join(db_root, fname)
        shard = storage.load_json_retry(path)
        for term, freq in pairs:
            merge_posting(shard, term, url, freq, origin, depth)
        storage.save_shard_atomic(db_root, pairs[0][0], shard)
