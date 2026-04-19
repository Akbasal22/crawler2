"""AND search over on-disk shards; smallest-postings-first intersection."""

from __future__ import annotations

from typing import Dict, List, Tuple

from wiki_search import storage
from wiki_search.tokenize import parse_query_terms

TOP_K = 50
Meta = Dict[str, object]


def search(db_root: str, query: str, *, top_k: int = TOP_K) -> List[Tuple[str, str, int]]:
    terms = parse_query_terms(query)
    if not terms:
        return []

    shard_cache: dict[str, dict] = {}

    def load_shard_for_term(term: str) -> dict:
        path = storage.shard_path(db_root, term)
        if path not in shard_cache:
            shard_cache[path] = storage.load_json_retry(path)
        return shard_cache[path]

    postings_list: list[tuple[str, dict]] = []
    for t in terms:
        shard = load_shard_for_term(t)
        post = shard.get(t) or {}
        if not isinstance(post, dict):
            post = {}
        postings_list.append((t, post))

    postings_list.sort(key=lambda x: len(x[1]))
    pivot_term, pivot_post = postings_list[0]
    if not pivot_post:
        return []

    candidates = set(pivot_post.keys())
    per_url: dict[str, dict[str, Meta]] = {
        u: {pivot_term: pivot_post[u]} for u in candidates
    }

    for t, post in postings_list[1:]:
        if not post:
            return []
        candidates &= post.keys()
        if not candidates:
            return []
        for u in candidates:
            per_url[u][t] = post[u]

    # Drop URLs eliminated during intersection to free memory.
    for u in list(per_url):
        if u not in candidates:
            del per_url[u]

    def rank_key(u: str):
        meta = per_url[u]
        score = sum(int(meta[ti].get("frequency", 0)) for ti in terms)  # type: ignore[union-attr]
        min_depth = min(int(meta[ti].get("depth", 0)) for ti in terms)  # type: ignore[union-attr]
        return (-score, min_depth, u)

    ranked_urls = sorted(candidates, key=rank_key)
    out: List[Tuple[str, str, int]] = []
    first = terms[0]
    for u in ranked_urls[:top_k]:
        meta = per_url[u][first]
        origin = str(meta.get("origin", ""))
        min_depth = min(int(per_url[u][ti].get("depth", 0)) for ti in terms)  # type: ignore[union-attr]
        out.append((u, origin, min_depth))
    return out
