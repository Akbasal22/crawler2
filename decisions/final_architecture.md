# Final Architecture Decisions

**Sources**: [agent_outputs/requirements_output.md](../agent_outputs/requirements_output.md), [agent_outputs/architecture_output.md](../agent_outputs/architecture_output.md), [agent_outputs/crawler_output.md](../agent_outputs/crawler_output.md), [agent_outputs/search_output.md](../agent_outputs/search_output.md), [agent_outputs/review_output.md](../agent_outputs/review_output.md)

This document is the **authoritative baseline** for implementation. It resolves or defers open questions from the handoffs and folds in **reviewer priorities**.

---

## 1. Product Shape

- **Localhost** crawler + search over **`https://en.wikipedia.org/wiki/*`**.
- **Python 3.8+**, **stdlib-first** HTTP/HTML (no Scrapy/Selenium), bespoke inverted index (no Elasticsearch/Solr).
- **Search during indexing** with **eventual consistency** (UI explains possible staleness).
- **Back pressure** visible: queue depth, crawl progress, which limit is active.
- **Checkpoint + resume** for crawl state.

---

## 2. Logical API & App Boundary

- `index(origin: str, k: int) -> None` and `search(query: str) -> list[tuple[str, str, int]]` as logical operations behind a **Flask** (recommended) or CLI façade.
- **Concurrent crawl requests**: **Not allowed** concurrently—serialize with an app-level **crawl lock**; return a clear error or queue user action.

---

## 3. Runtime Architecture

### 3.1 Modules

`URLFrontier`, `HTTPFetcher`, `HTMLParser`, `Indexer`, `Storage`, `SearchEngine`, `BackPressureController`, `StatePersistence`, `App/UI`.

### 3.2 Concurrency

- **MVP default**: **Single-threaded** crawl loop (fetch → parse → index → checkpoint) for simplest correctness.
- **Threaded fetch (optional, off by default)**: Only with a **central rate limiter** and a **single writer** owning frontier, `visited`, indexer, and checkpoints; fetch workers pass immutable results via `queue.Queue`.

### 3.3 Back-pressure defaults

| Parameter | Default |
|-----------|---------|
| `MaxQueueDepth` | 10_000 |
| `MaxRPS` | 5 |
| `MaxPages` | unset (optional cap in config) |

When a limit trips, the UI shows **which** limit and crawl **pauses** enqueue or fetch accordingly.

---

## 4. Data on Disk

### 4.1 Index shards

- Paths: `db/a.data` … `db/z.data`, plus `db/other.data`.
- Format: UTF-8 **JSON** dict: `term → { url → { frequency, origin, depth } }`.
- Writes: **`temp` file + `os.replace`** into target shard (atomic on same volume).

### 4.2 Crawl state

- Path: `db/crawl_state.json`.
- Checkpoint **every 100 successfully indexed pages** or **60 seconds**, whichever comes first.
- Stores frontier, visited set snapshot, parameters, counters, schema version.

---

## 5. Crawl Semantics (chosen)

### 5.1 Frontier & deduplication

- **BFS** deque of `(url, origin, depth)`.
- **Reviewer resolution — visited timing**: Mark a URL **`visited` only after a successful fetch + parse** (or at least after successful fetch) so transient network errors do not permanently blacklist unseen pages. **Do not** use enqueue-time visited for correctness-critical dedup; optional separate `scheduled` set if needed to avoid duplicate enqueue—if used, must not block retries after failure.

### 5.2 Fetch policy

- Stdlib HTTP, **10s** timeout, **5 RPS**, **≤5** redirects with loop detection.
- Retries: up to **3** for timeouts / 5xx / 429 with backoff **0.5s, 1s, 2s**.
- **User-Agent** identifies bot as educational/local.

### 5.3 Parsing & tokens

- Extract links and text; **`html.unescape` before tokenization**.
- **Reviewer resolution — tokenizer**: Use **Unicode-aware** tokenization shared by crawler and search (single module), not ASCII-only `re` word splitting.
- Lowercase, **min length 3**, shared **stop word** list (as in crawler output; keep in one module).

### 5.4 URL normalization

- HTTPS, strip fragments, preserve **case-sensitive** wiki title paths, resolve relative `/wiki/`.
- Best-effort canonicalization for `index.php?title=`; if ambiguous, keep original.

---

## 6. Search Semantics (chosen)

- Query parsing **mirrors** crawler token rules (same function + stop list).
- **AND** semantics across terms.
- Ranking: **sum of per-term frequencies** on matching URL; tie-break **smaller depth** (use **minimum depth across matched terms**), then lexicographic URL.
- **TOP_K = 50** results as `(url, origin, depth)`.
- Shard reads: retry on `JSONDecodeError` / transient lock (**≥3** attempts, small backoff); optional LRU cache keyed by path + `mtime`.

### 6.1 Reviewer micro-optimization (accepted)

- When intersecting postings, **start from the smallest posting list** among query terms to reduce work (cheap win).

### 6.2 Indexer consistency rule (accepted)

- When the same URL appears again in a shard (should be rare), **do not overwrite** `origin`/`depth` inconsistently; merge frequencies only.

---

## 7. Failure & UX Policies

- **Disk full / write error**: Stop crawl, show error, attempt checkpoint only if safe.
- **Corrupt shard**: Surface readable error; offer recovery guidance (delete shard or rebuild) — implementation detail.
- **Windows file locking**: allow slightly higher read retry count/backoff than Linux.

---

## 8. Deferred / Nice-to-Have (explicitly not blocking MVP)

- SQLite-backed `visited` or frontier for very large crawls.
- JSONL append-only shards with compaction (reduce write amplification).
- Optional OR-query mode in UI.
- Explicit `robots.txt` fetch/parse (still polite via 5 RPS regardless).

---

## 9. Traceability Matrix

| Concern | Decision owner (artifact) |
|---------|---------------------------|
| Scope & API | requirements_output |
| Modules & atomic shards | architecture_output |
| BFS + fetch + tokenization | crawler_output |
| Query + ranking | search_output |
| Unicode tokenizer, visited timing, threading caution | review_output → **merged here** |

---

## 10. Implementation Order (suggested)

1. Shared `tokenize` + `stopwords` + URL utils.  
2. Storage + atomic shard writer + empty search.  
3. Fetcher + parser + indexer loop + metrics.  
4. Checkpoint/resume.  
5. Flask UI: crawl controls, metrics, search box.  
6. Stress tests: resume, concurrent search, large page, redirect loop.

This file ends the **design-only** phase; coding should follow these decisions unless a future review explicitly revises them.
