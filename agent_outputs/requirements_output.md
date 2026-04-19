# Requirements Output — Wikipedia Crawler & Search (localhost)

## 1. Purpose

Define testable functional and non-functional requirements for a **single-machine**, **Python** system that crawls **English Wikipedia** (`https://en.wikipedia.org/wiki/*`), builds a **word-frequency inverted index** on disk, supports **search during active indexing**, exposes **queue depth / progress / back pressure**, and supports **checkpoint and resume**.

---

## 2. Functional Requirements

### 2.1 Core API (logical; implementation may wrap in CLI/UI)

| Capability | Signature / behavior | Notes |
|------------|----------------------|--------|
| Start / extend crawl | `index(origin: str, k: int) -> None` | Begin (or resume) BFS from `origin` to maximum **link depth** `k` (origin depth = 0). Only enqueue/process URLs matching the Wikipedia wiki path pattern. |
| Search | `search(query: str) -> list[tuple[str, str, int]]` | Returns ranked list of **(url, origin, depth)** triples. **Relevance** is defined as **in-document word frequency** (see §3). |

### 2.2 Crawling & indexing

- **Scope**: Fetch and parse only URLs under `https://en.wikipedia.org/wiki/` (policy for redirects landing outside wiki namespace TBD at architecture; default: drop or stop following when leaving scope).
- **No duplicate page fetches**: Each canonical URL is visited at most once per crawl state (normalization rules delegated to crawler design; must be specified).
- **Depth**: Do not expand or fetch pages whose **depth from the chosen origin along discovered wiki links** exceeds `k`.
- **Incremental indexing**: Each successfully parsed page updates persistent index storage **without** requiring a full batch rebuild (enables search-while-indexing).
- **Back pressure**: System MUST enforce configurable limits (at minimum: **max frontier queue depth**, **max requests per second**, optional **max pages per run**) and MUST surface limit hits in the UI/CLI (queue depth, paused state, or throttling visible to the user).

### 2.3 Search during indexing

- **Concurrent use**: `search` MUST return results against the **latest persisted index state** while `index` may still be running (eventual consistency acceptable; no requirement for strict serializability).

### 2.4 Observability & control

- UI or CLI MUST show at least: **crawl progress** (e.g., pages fetched / indexed), **frontier queue depth**, and **back-pressure / limit status** (which limit, if any, is active).
- User can initiate search and view results while crawl is running.

### 2.5 Persistence & resume

- **Checkpoint**: Persist crawl state periodically so an interrupted run can resume without re-fetching already processed URLs.
- **Resume**: Reload frontier, visited set (or equivalent), and crawl parameters; continue from last consistent checkpoint.

---

## 3. Data Requirements

### 3.1 Inverted index (on disk)

- Persist a **word → postings** structure partitioned for scalability (e.g., **one file per first character** of term: `a.data` … `z.data`, plus digits bucket if needed).
- Each posting MUST retain **per-URL** metadata sufficient to emit search results:
  - **url**: canonical page URL
  - **origin**: seed URL for the crawl component that reached this page (propagated along BFS)
  - **depth**: depth of this URL from that origin in the crawl tree
  - **frequency**: count of term occurrences in that document (after shared tokenization rules)

### 3.2 Crawl state

- Separate state store (e.g., JSON) for **frontier**, **visited**, **last checkpoint time / version**, and counters for progress.

### 3.3 Format

- Human-auditable structured format preferred (**JSON**); **pickle** acceptable if documented and versioned (trade security/portability).

---

## 4. Non-Functional Requirements

| ID | Requirement |
|----|----------------|
| NFR-1 | **Language**: Python 3.8+ |
| NFR-2 | **HTTP**: Standard library or lightweight native client (e.g., `urllib`, `http.client`); **no** Scrapy/Selenium/playwright-style crawlers |
| NFR-3 | **HTML**: `html.parser` (stdlib) and/or regex-based extraction; **no** heavy DOM frameworks as core dependency |
| NFR-4 | **Search**: Bespoke inverted index + ranking; **no** external search engine |
| NFR-5 | **Deployment**: Single machine; localhost; file-based persistence |
| NFR-6 | **Politeness**: Rate limit outbound requests (default target **~5 req/s** unless overridden with documented justification) |
| NFR-7 | **Robustness**: Timeouts, bounded redirects, retries with backoff for transient failures; skip or log permanent failures |

---

## 5. Edge Cases & Constraints

1. **Circular links**: Prevent infinite loops via visited / in-flight deduplication.
2. **Duplicate URLs**: Normalization (fragments, default ports, percent-encoding) must not double-fetch the same page.
3. **Broken links**: HTTP errors → log, skip, continue.
4. **Timeouts / slow peers**: Timeout per request; retry policy for 5xx / network errors.
5. **Redirect chains**: Bounded hops; detect loops.
6. **Large HTML**: Avoid unbounded memory (streaming or chunked processing).
7. **Non-ASCII / encoding**: UTF-8 decode with replacement; tokenization must not crash on malformed bytes.
8. **Wikipedia-specific**: Only `https://en.wikipedia.org/wiki/*` enqueued; relative `/wiki/...` resolved to absolute.
9. **Case in titles**: URLs may be case-sensitive paths; normalization must not incorrectly merge distinct titles (decision in crawler).
10. **HTML entities**: Tokenization should not split words on entities (`&nbsp;`, etc.)—decode or normalize before tokenizing.
11. **Empty / stop-word-only queries**: Define behavior (empty result set).
12. **Disk full / write failure**: Detect and surface; crawl should fail safe (no silent corruption).

---

## 6. Acceptance Criteria

- [ ] Crawl from a valid wiki `origin` respects depth `k` and **does not** re-fetch the same canonical URL after it is marked visited (post-resume semantics consistent with checkpoint).
- [ ] Index files exist and are updated **incrementally** during crawl.
- [ ] `search` returns **(url, origin, depth)** triples ranked primarily by **frequency**, with a documented tie-break (e.g., shallower depth first).
- [ ] Search returns correct results **while** indexing is running (may be slightly stale; no hard crash).
- [ ] UI/CLI shows **queue depth**, **progress**, and **active back-pressure / limits**.
- [ ] After interrupt, **resume** continues without revisiting completed URLs.

---

## 7. Non-Goals

- Distributed crawling, sharded index clusters, or cloud object storage as primary store.
- PageRank, BM25, TF-IDF, or ML ranking (unless added later as optional extension).
- Non-English Wikipedia editions or arbitrary open-web crawling.
- JavaScript-rendered content (no headless browser requirement).
- Strong transactional consistency between readers and indexer beyond “best effort” + atomic file replacement where feasible.

---

## 8. Required Handoff (AGENTS.MD)

### 1. Decision Summary

- Single-machine **BFS** crawl to depth `k` over **en.wikipedia.org/wiki/** only, with **deduplication**, **incremental disk index** partitioned by first letter, **search while indexing**, **visible back pressure**, and **checkpoint/resume**.

### 2. Proposed Changes

- Baseline requirements document for downstream **Architecture** agent: modules, storage paths, concurrency model, and back-pressure policy must be derived from this file.

### 3. Risks

- Ambiguity in **URL canonicalization** vs. Wikipedia case rules could cause missed duplicates or incorrect merging.
- **Eventual consistency** may confuse users expecting immediate post-index visibility; must be documented in UX.

### 4. Open Questions

- Exact **URL normalization** policy (query strings, `index.php?title=`, mobile domains) — architecture + crawler must decide and document.
- Whether **multiple concurrent `index` calls** are allowed or serialized.
- Preferred **UI** stack (Flask vs. CLI-only) for MVP.

### 5. Handoff

**To Architecture Agent**: Use this document as the sole requirements baseline. Produce module decomposition, data flow, on-disk layout (`db/*.data`, crawl state), default back-pressure parameters (queue cap, RPS, optional page cap), concurrency model (default single-threaded with optional fetch pool), failure/recovery story, and how search reads index files without blocking the indexer. Explicitly address Open Questions with proposed defaults.
