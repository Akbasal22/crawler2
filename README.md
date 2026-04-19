# Wiki-search

Single-process **Python 3.8+** crawler for `https://en.wikipedia.org/wiki/*` with a **JSON shard inverted index**, **search while indexing** (run search from a second terminal), **back-pressure defaults** (queue cap, 5 RPS), and **checkpoint/resume**.

Design baseline: [decisions/final_architecture.md](decisions/final_architecture.md).

## Requirements

- Python 3.8+
- Network access to `en.wikipedia.org`
- **No third-party packages** (stdlib only)

## CLI

Run from the project root (or set `PYTHONPATH`).

```bash
# Inspect queue depth, live back pressure, checkpoint summary (JSON)
python -m wiki_search status

# Crawl from a wiki URL to depth k (blocking)
python -m wiki_search index "https://en.wikipedia.org/wiki/Penguin" 2

# Optional limits (see wiki_search/config.py defaults)
python -m wiki_search index "https://en.wikipedia.org/wiki/Penguin" 2 --max-pages 500 --max-queue-depth 8000

# Resume after interrupt (same origin + depth as checkpoint)
python -m wiki_search index "https://en.wikipedia.org/wiki/Penguin" 2 --resume

# If crawl.lock is stale after a crash
python -m wiki_search index "https://en.wikipedia.org/wiki/Penguin" 2 --resume --force

# AND search (shared tokenizer + stopwords with indexer)
python -m wiki_search search emperor penguin
```

Use `--db /path/to/db` to override the default `./db`.

### Search while indexing

1. Terminal A: `python -m wiki_search index ORIGIN K`
2. Terminal B: `python -m wiki_search search your query` and/or `python -m wiki_search status`

The indexer writes shards with **temp file + `os.replace`**; search retries reads on partial JSON.

## Implementation notes (milestones)

| Milestone | What shipped |
|-----------|----------------|
| **M1 — Text + URLs** | `wiki_search/tokenize.py` (Unicode-aware tokens, shared stopwords), `wiki_search/urls.py` (normalize, wiki scope), `wiki_search/storage.py` (shard paths, atomic JSON writes, read retries). |
| **M2 — Fetch + index** | `wiki_search/fetcher.py` (5 RPS, 10s timeout, ≤5 redirects, retries), `wiki_search/html_extract.py` (`html.parser` + link extraction), `wiki_search/indexer.py` (per-page shard merges), `wiki_search/backpressure.py`, `wiki_search/state.py`, `wiki_search/live_status.json`, `wiki_search/lockfile.py`. |
| **M3 — Crawl + CLI** | `wiki_search/crawler.py` (BFS, `visited` after successful index, `discovered` dedup, checkpoints every 100 pages / 60s), `wiki_search/search_engine.py` (smallest-postings-first AND, top 50), `wiki_search/cli.py` (`index`, `search`, `status`). |
| **M4 — Packaging** | `pyproject.toml`, this README. |

## Module map

| Module | Role |
|--------|------|
| `config.py` | `CrawlLimits`, default `db/` path |
| `crawler.py` | Main BFS loop + checkpoints + live status |
| `fetcher.py` | Rate-limited HTTP |
| `html_extract.py` | Text + wiki links |
| `indexer.py` | Posting merges into letter shards |
| `search_engine.py` | Query parse + ranking |
| `state.py` | `crawl_state.json` |
| `live_status.py` | `live_status.json` for cross-process `status` |
| `lockfile.py` | Exclusive crawl lock |

## Polite crawling

Respect Wikipedia’s load: defaults include **5 requests/s**, a descriptive **User-Agent**, and bounded redirects/retries. Adjust `--max-rps` only if your use case allows.
