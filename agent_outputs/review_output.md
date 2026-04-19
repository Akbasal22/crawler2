# Review / Critique Output

**Inputs**: [agent_outputs/requirements_output.md](requirements_output.md), [agent_outputs/architecture_output.md](architecture_output.md), [agent_outputs/crawler_output.md](crawler_output.md), [agent_outputs/search_output.md](search_output.md), [agents/reviewer_agent.md](../agents/reviewer_agent.md)

This document challenges the four design artifacts **by filename** and records risks, mitigations, and priorities.

---

## A. Cross-Cutting Findings

### A.1 Tokenizer parity (`requirements_output.md` + `crawler_output.md` + `search_output.md`)

- **Issue**: Crawler uses ASCII-centric regex; Wikipedia content is heavily **non-ASCII**. Users searching unicode words may get **systematic misses**.
- **Probability**: **High** for non-English tokens; **Medium** overall.
- **Mitigation**: Switch to **Unicode-aware** tokenization (`regex` module or `str.isalpha` segmentation) in a **shared** `tokenize.py`.
- **Priority**: **Must fix** before claiming “Wikipedia-scale” relevance.

### A.2 JSON shard read/modify/write per page (`architecture_output.md`, `crawler_output.md`)

- **Issue**: Loading entire shard JSON, merging, and rewriting for **each page** scales poorly (O(shard size) per page touching rare letters still costly when shard grows).
- **Probability**: **High** at tens of thousands of pages.
- **Mitigation (nice)**: Append-only **JSONL** per shard + periodic compaction **or** embed **SQLite** per shard.
- **Priority**: **Nice to have** for MVP; **Must fix** for large graded crawls if performance is scored.

---

## B. Review of `requirements_output.md`

| Topic | Observation | Mitigation | Priority |
|-------|-------------|------------|----------|
| Eventual consistency UX | Users may not understand stale/absent results mid-write. | Document in UI banner; optional “last index mtime”. | Nice |
| Disk full | Mentioned but no required behavior. | Define: stop crawl, surface error, checkpoint best-effort. | Must fix (implementation) |
| Concurrent `index` | Left open; architecture picks serialization—good. | Keep global crawl lock; document API error. | Must fix (implementation) |

**Bottleneck note**: Requirements imply **large visited** sets—acceptable RAM-wise up to ~1M URLs but JSON serialization in checkpoints will **dominate** pause times.

---

## C. Review of `architecture_output.md`

### C.1 Concurrency & thread safety

- **Issue**: “Optional threaded fetchers” plus shared `visited` / frontier without a **fully specified locking protocol** invites data races.
- **Probability**: **High** if threading enabled naïvely.
- **Mitigation**: **Default single-threaded** crawl loop; if threading: **single writer** thread owning `visited`, frontier mutations, and indexer; fetch threads deliver **immutable** `(bytes, final_url)` records via `queue.Queue`.
- **Priority**: **Must fix** before enabling threads.

### C.2 Crawl state in JSON

- **Issue**: `visited` as giant list in `crawl_state.json` → huge memory + slow JSON parse.
- **Probability**: **Medium** >50k URLs.
- **Mitigation**: Externalize visited to **SQLite** or **newline-delimited URL hash** file; checkpoint incrementally.
- **Priority**: Nice to have (track as stretch).

### C.3 Search-while-indexing

- **Strength**: Atomic `os.replace` + read retry (search_output) is coherent.
- **Residual risk**: Windows antivirus / indexer briefly locking files → reads fail more than Linux.
- **Mitigation**: Retry backoff already proposed; widen max retries on Windows in implementation.
- **Priority**: Nice

---

## D. Review of `crawler_output.md`

### D.1 Enqueue-time `visited` + permanent skip on failure

- **Issue**: Transient failures permanently skip a URL never fetched.
- **Probability**: **Medium** on flaky networks.
- **Mitigation**: Maintain small **failed_once** queue retried after crawl or cap-based backoff; or mark **visited only after successful fetch**.
- **Priority**: **Must fix** if correctness > coverage; **Nice** if assignment favors simplicity—**recommend** moving `visited.add` to **post-success** to avoid starvation of never-fetched URLs.

### D.2 URL normalization

- **Strength**: Preserves case in path—good for Wikipedia.
- **Risk**: `index.php?title=` normalization incomplete cases could still duplicate.
- **Mitigation**: Add tests for known tricky titles; fallback keeps original string.
- **Priority**: Nice

### D.3 Rate limiting vs. threading

- **Issue**: 5 RPS global cap negates much benefit from multiple fetch threads unless **careful shared limiter**.
- **Mitigation**: Central token bucket in fetcher layer.
- **Priority**: Must fix if threads enabled

---

## E. Review of `search_output.md`

### E.1 AND intersection performance

- **Issue**: Starting from all URLs of first term can be huge for common words.
- **Probability**: **Medium** for stopword leakage or very common tokens (should be filtered).
- **Mitigation**: Choose **smallest posting list first** as pivot for intersection.
- **Priority**: **Nice to have** (micro-optimization) but cheap win.

### E.2 Metadata consistency across terms

- **Issue**: Assumes `origin`/`depth` consistent per URL across terms; indexer should enforce **single source** when merging same URL.
- **Probability**: Low if single writer.
- **Mitigation**: On upsert, **do not overwrite** existing `origin/depth` if URL already present (idempotent).
- **Priority**: Must fix (implementation detail)

### E.3 Ranking depth definition

- **Issue**: `min(depth)` across terms is heuristic; spec said **depth** in triple—acceptable if documented.
- **Mitigation**: Document in UI help; optionally return depth from **first term** only for interpretability.
- **Priority**: Nice (clarification)

---

## F. Specific Risks to Test (checklist)

- [ ] Resume after kill -signal mid-checkpoint: frontier consistent?
- [ ] Parallel search + crawl: no crash under 10k queries (smoke).
- [ ] Large page (1–5 MB HTML): memory stable.
- [ ] Redirect loop: capped at 5.
- [ ] Corrupt shard file: system fails gracefully with user-visible error.

---

## G. Required Handoff (AGENTS.MD)

### 1. Decision Summary

- Designs are **internally consistent** and meet assignment themes; main gaps are **tokenizer internationalization**, **visited lifecycle vs failures**, **JSON shard write amplification**, and **threading details** if enabled.

### 2. Proposed Changes

- **Must-fix recommendations**: shared Unicode-aware tokenizer; **visited marks after successful fetch** (or explicit retry queue); single-writer discipline; deterministic disk-full behavior; smallest-list-first AND intersection (cheap).
- **Nice**: SQLite visited / JSONL shards; Windows-tuned retry counts.

### 3. Risks

- Without lifecycle fix, crawls may **under-cover** on unstable networks.
- Without tokenizer fix, **non-ASCII queries** misbehave.

### 4. Open Questions

- Grading emphasis on **coverage vs simplicity** determines whether enqueue-time visited is acceptable.

### 5. Handoff

**To Coordinator / Final architecture**: Incorporate **must-fix** items into the authoritative architecture decision log; mark **nice** items as deferred optimizations. Ensure `decisions/final_architecture.md` picks explicit defaults for threading (off), tokenizer (Unicode-aware), and visited timing (post-success recommended).
