# Architecture Output — Wikipedia Crawler & Search

**Inputs**: [agent_outputs/requirements_output.md](requirements_output.md), [agents/architecture_agent.md](../agents/architecture_agent.md)

---

## 1. Module Decomposition

| Module | Responsibility |
|--------|------------------|
| **URLFrontier** | BFS queue of `(url, origin, depth)`; enqueue with depth checks; respect back-pressure before enqueue. |
| **HTTPFetcher** | Politeness (RPS), timeouts, redirect cap, retries w/ exponential backoff; returns bytes + final URL + status. |
| **HTMLParser** | Extract outbound wiki links and visible text using stdlib `html.parser` and/or targeted regex; pluggable tokenizer hook. |
| **Indexer** | Tokenize page text → update in-memory shard merge → **atomic write** to correct `db/{bucket}.data` file. |
| **Storage** | File I/O helpers: load/merge/save JSON shards; temp-file + `os.replace` for atomicity. |
| **SearchEngine** | Parse query, load only needed shards, AND intersection, rank, return top-K triples. |
| **BackPressureController** | Tracks `MaxQueueDepth`, `MaxRPS`, `MaxPages`; signals “paused / throttled” to UI. |
| **StatePersistence** | Read/write `db/crawl_state.json` (frontier serialization, visited serialization, counters, schema version). |
| **App / UI** | Flask (recommended) or CLI: start/stop crawl, show metrics, run search. |

---

## 2. Data Flow

```
User (origin, k) ─► URLFrontier ─► HTTPFetcher ─► HTMLParser ─► Indexer ─► Storage (db/*.data)
                     ▲                    │                         │
                     │                    └── links ──────────────┘
                     └── BackPressureController (gates enqueue / fetch loop)

User query ─► SearchEngine ─► Storage (read shards) ─► ranked results

StatePersistence ◄──► URLFrontier   (checkpoint / resume)
```

---

## 3. On-Disk Layout

```
db/
  a.data … z.data          # JSON object: term → { url: { frequency, origin, depth } }
  other.data               # Optional bucket for non-[a-z] leading chars (digits, unicode)
  crawl_state.json         # Frontier queue, visited set (as lists), crawl params, stats
  tmp/                     # Optional: writer temp files before atomic replace
```

**Shard key**: Lowercased term, first Unicode letter → `a`–`z`; if not a–z, route to `other.data`.

**Index JSON shape** (per shard file):

```json
{
  "penguin": {
    "https://en.wikipedia.org/wiki/Penguin": {
      "frequency": 12,
      "origin": "https://en.wikipedia.org/wiki/Penguin",
      "depth": 0
    }
  }
}
```

**Crawl state** (illustrative):

```json
{
  "schema_version": 1,
  "origin": "https://en.wikipedia.org/wiki/Penguin",
  "k": 2,
  "frontier": [["https://en.wikipedia.org/wiki/Bird", "https://en.wikipedia.org/wiki/Penguin", 1]],
  "visited": ["https://en.wikipedia.org/wiki/Penguin"],
  "pages_fetched": 1,
  "last_checkpoint_utc": "2026-04-12T12:00:00Z"
}
```

For large visited sets, **visited** may be stored as a **newline-delimited hash file** in a follow-on optimization; MVP uses JSON list or embedded set serialized to list (acceptable for moderate crawls).

---

## 4. Concurrency Model

- **Default**: **Single-threaded** crawl loop (simplest correctness story for frontier + visited + single writer).
- **Optional upgrade**: Thread pool fetchers feeding a `queue.Queue` of fetch jobs; **only one writer thread** updates visited + indexer + state (or use locks—reviewer may prefer single writer).
- **Search**: Read-only opens of shard files; tolerate stale reads; rely on **atomic replace** on writes.

---

## 5. Back Pressure

| Control | Default (configurable) | Behavior |
|---------|------------------------|----------|
| `MaxQueueDepth` | 10_000 | If frontier ≥ cap, **pause enqueue** / wait; surface “queue full” in UI. |
| `MaxRPS` | 5 | Token bucket or min interval 200ms between requests. |
| `MaxPages` | None or 100_000 | Hard stop crawl with clear user message. |

---

## 6. Failure & Recovery

- **Checkpoint**: Every **100 successfully indexed pages** or **60 seconds**, whichever comes first (aligns with crawler brief).
- **Network**: 3 retries with backoff (0.5s, 1s, 2s) for timeouts / 5xx; 4xx → skip.
- **Parse errors**: Log URL, skip page, continue.
- **Disk writes**: Write to `db/tmp/<shard>.<uuid>.tmp` then `os.replace` into `db/<shard>.data`.

---

## 7. Search-While-Indexing

- Indexer performs **atomic shard replacement**; search loads shard JSON **per query** (MVP) or keeps a small LRU cache with **mtime** invalidation.
- No read locks required; occasional `JSONDecodeError` on read → retry once (writer may be mid-replace).

---

## 8. URL Policy (defaults resolving requirements open questions)

- **Allowed seed / enqueue**: `https://en.wikipedia.org/wiki/` + title path; resolve relative `/wiki/...` to absolute.
- **Strip fragment** (`#section`) for dedup key.
- **Query strings**: Dropped for dedup **unless** `title=` pattern appears—MVP: **normalize to canonical wiki URL** where possible; otherwise keep full URL string for safety (crawler agent refines).
- **Concurrent `index` calls**: **Serialized** via a global crawl lock in the app layer (second call returns 409 or queues).

---

## 9. Required Handoff (AGENTS.MD)

### 1. Decision Summary

- **Layered pipeline** with optional threaded fetch but **single-writer** indexing; **JSON shards** by first letter; **atomic writes**; **Flask-friendly** app boundary; **serialized** concurrent crawl requests.

### 2. Proposed Changes

- Crawler agent: specify exact BFS loop, URL normalization, redirect policy, tokenizer/stopwords alignment with indexer.
- Search agent: specify query parsing, intersection, ranking, top-K=50, cache policy.

### 3. Risks

- Large **visited** / **frontier** in JSON state file → memory and parse cost at scale.
- Single-threaded loop may be **CPU-bound** on parsing before network limits.

### 4. Open Questions

- Whether to spill **visited** to SQLite for >100k URLs (deferred).
- Exact Wikipedia **canonical URL** rules for `index.php?title=` (deferred to crawler).

### 5. Handoff

**To Crawler Agent**: Implement frontier algorithm, fetch policy, parsing, tokenization, incremental indexer integration, and checkpoint format compatible with `db/crawl_state.json` and shard writers described here.

**To Search Agent** (after crawler): Align tokenization and stopword list with crawler; define lazy shard loading, AND semantics, ranking, and top-K.
