"""Unicode-aware tokenization shared by indexer and search (final_architecture)."""

from __future__ import annotations

import html
import re

from wiki_search.stopwords import STOP_WORDS

# Keep apostrophes inside tokens (e.g. don't -> dont after strip)
_TOKEN_CHAR = re.compile(r"[\w']", re.UNICODE)


def normalize_text_for_tokens(text: str) -> str:
    return html.unescape(text).lower()


def iter_tokens(lower_text: str):
    """Yield raw token strings (before stop/min-length filter)."""
    buf: list[str] = []
    for ch in lower_text:
        if _TOKEN_CHAR.match(ch):
            buf.append(ch)
        else:
            if buf:
                yield "".join(buf)
                buf.clear()
    if buf:
        yield "".join(buf)


def filter_terms(tokens: list[str], min_len: int = 3) -> list[str]:
    out: list[str] = []
    for t in tokens:
        if len(t) < min_len:
            continue
        if t in STOP_WORDS:
            continue
        out.append(t)
    return out


def tokenize_document(text: str, min_len: int = 3) -> dict[str, int]:
    """Word frequencies for indexing (lowered terms)."""
    lowered = normalize_text_for_tokens(text)
    freq: dict[str, int] = {}
    for raw in iter_tokens(lowered):
        if len(raw) < min_len or raw in STOP_WORDS:
            continue
        freq[raw] = freq.get(raw, 0) + 1
    return freq


def parse_query_terms(query: str, min_len: int = 3) -> list[str]:
    """Same rules as document tokenization; return unique-order terms for AND search."""
    lowered = normalize_text_for_tokens(query.strip())
    seen: set[str] = set()
    ordered: list[str] = []
    for raw in iter_tokens(lowered):
        if len(raw) < min_len or raw in STOP_WORDS:
            continue
        if raw not in seen:
            seen.add(raw)
            ordered.append(raw)
    return ordered
