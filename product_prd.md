# Product Requirements Document — Wikipedia Crawler & Local Search

## 1. Overview

A single-machine, Python-only system that crawls English Wikipedia to a configurable link depth, builds a persistent inverted index on disk, and serves keyword search queries — including while indexing is still active. The system exposes a CLI for initiating crawls, running searches, and inspecting system state. Crawls can be interrupted and resumed without starting from scratch.

---

## 2. Problem Statement

Research and educational workflows often require a local, offline-capable corpus of Wikipedia articles relevant to a specific topic. Existing solutions either require third-party crawl frameworks (Scrapy), cloud infrastructure, or do not support incremental indexing. This system fills the gap: a zero-dependency, single-process tool that can crawl, index, and search Wikipedia on a laptop.

---

## 3. Goals and Non-Goals

### Goals
- Crawl Wikipedia articles via BFS to at most depth `k` from an origin URL
- Build a word-frequency inverted index that grows incrementally as pages are crawled
- Support keyword search returning `(url, origin, depth)` triples, running concurrently with indexing
- Enforce back-pressure (max queue depth, max RPS, optional max pages) to prevent resource exhaustion
- Checkpoint crawl state every 100 pages or 60 seconds; resume from checkpoint after interruption
- Provide CLI commands: `index`, `search`, `status`

### Non-Goals
- Multi-machine or distributed crawling
- PageRank, TF-IDF, or ML-based ranking (word frequency is the relevance signal)
- Crawling non-English or non-Wikipedia domains
- Real-time push notifications or a web UI
- External package dependencies

---

## 4. Functional Requirements

### 4.1 `index(origin: str, k: int) -> None`

| Attribute | Specification |
|-----------|--------------|
| Input | `origin`: a valid `https://en.wikipedia.org/wiki/` article URL; `k`: non-negative integer depth limit |
| Crawl scope | Only URLs matching `https://en.wikipedia.org/wiki/<Article>`. Non-article namespaces (`Special:`, `Talk:`, `Category:`, `File:`, `Template:`, `Help:`, `Portal:`, `Wikipedia:`, `Draft:`, `Module:`, etc.) are excluded. |
| Deduplication | Each canonical URL is fetched at most once per crawl session |
| Depth | URLs at depth > k are never enqueued or fetched |
| Back pressure | Enqueuing pauses when `len(frontier) >= max_queue_depth`; fetch rate is capped at `max_rps` |
| Indexing | Each successfully fetched page is tokenized and merged into the on-disk index immediately (enables search-while-indexing) |
| Checkpointing | Crawl state (frontier, visited set, counters) is saved every 100 pages or 60 seconds |
| Resume | Re-running with `--resume` restores the frontier and visited set from the last checkpoint |
| Lock | A single `crawl.lock` file prevents concurrent crawlers on the same `db/` directory |

### 4.2 `search(query: str) -> List[Tuple[str, str, int]]`

| Attribute | Specification |
|-----------|--------------|
| Input | Free-text query string |
| Semantics | AND: only URLs containing **all** query terms are returned |
| Relevance | Sum of per-term word frequencies in the document (higher = more relevant) |
| Tie-breaking | Minimum discovery depth (shallower = preferred); then lexicographic URL |
| Output | Ordered list of `(relevant_url, origin_url, depth)` triples, top 50 results |
| Concurrent use | Search reads latest persisted shard state; eventual consistency is acceptable |
| Tokenization | Same stop-word list and 3-character minimum as the indexer (shared `tokenize.py`) |

### 4.3 `status`

Returns current crawl metrics from `db/live_status.json`:
- `running`: whether a crawl is active
- `queue_depth`: current frontier size
- `pages_indexed`: cumulative count
- `active_back_pressure`: `null`, `"queue"`, or `"max_pages"`
- `current_url`: URL being fetched
- `origin` and `k` for the active crawl

---

## 5. Non-Functional Requirements

| Category | Requirement |
|----------|-------------|
| Language | Python 3.8+ |
| Dependencies | Standard library only (`urllib`, `html.parser`, `json`, `os`, `time`, `collections`) |
| Fetch politeness | Default 5 RPS; descriptive `User-Agent` per Wikipedia bot policy |
| Atomicity | Index shards are written via temp-file + `os.replace` (atomic on POSIX and NTFS) |
| Memory | Visited-URL set: ~50 MB for 1M URLs; acceptable on a modern laptop |
| Search latency | < 1 second for typical queries against a 10K-page index |
| Portability | Runs on macOS, Linux, and Windows (Python 3.8+) |

---

## 6. Data Model

### Index Shards (`db/a.data` … `db/z.data`, `db/other.data`)

```json
{
  "<term>": {
    "<article_url>": {
      "frequency": 12,
      "origin": "<seed_url>",
      "depth": 2
    }
  }
}
```

Terms are partitioned by first character into 27 shard files. Writes are atomic.

### Crawl State (`db/crawl_state.json`)

```json
{
  "schema_version": 1,
  "origin": "<seed_url>",
  "k": 2,
  "frontier": [["<url>", "<origin>", 1, 0]],
  "discovered": ["<url>"],
  "visited": ["<url>"],
  "failed": [],
  "pages_indexed": 247
}
```

### Live Status (`db/live_status.json`)

Written after every fetch; read by `status` command.

---

## 7. CLI Interface

```
python -m wiki_search index <ORIGIN> <K> [--resume] [--force]
                            [--max-pages N] [--max-queue-depth N] [--max-rps F]
                            [--db PATH]

python -m wiki_search search <TERM> [<TERM> ...]  [--db PATH]

python -m wiki_search status  [--db PATH]
```

---

## 8. Acceptance Criteria

- [ ] `index` crawls Wikipedia BFS to exactly depth `k`; no URL appears in the index twice
- [ ] `Special:`, `Talk:`, `Category:`, `File:`, `Template:`, and other non-article namespaces are never fetched or indexed
- [ ] `search` returns `(url, origin, depth)` triples sorted by relevance while `index` is running in another terminal
- [ ] `status` shows real-time queue depth and back-pressure state
- [ ] Interrupting `index` with Ctrl-C and re-running with `--resume` continues from the last checkpoint
- [ ] The system respects the configured RPS limit and pauses enqueuing when the queue cap is hit
- [ ] Zero external package dependencies; installs with `pip install -e .`
