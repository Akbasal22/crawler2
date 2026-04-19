# Multi-Agent Workflow — Wikipedia Crawler & Search

## Overview

This project was developed using a structured multi-agent AI workflow. Six specialized agents were defined, each with a distinct responsibility. Agents executed sequentially (with one parallel stage), and each agent's output became the input for the next. The final codebase is the product of those agent decisions, reviewed and accepted by the human developer at each stage.

The multi-agent approach was chosen to enforce separation of concerns during design: a single agent tasked with both requirements analysis and architecture would blend "what the system must do" with "how it will do it," leading to premature design decisions that are hard to reverse. Splitting those concerns across agents with explicit handoff documents created a paper trail of decisions and forced each concern to be resolved before the next one began.

---

## Agents

### Agent 1 — Requirements Agent
**File**: `agents/requirements_agent.md`  
**Output**: `agent_outputs/requirements_output.md`

**Responsibility**: Transform the raw assignment specification into a structured, testable requirements document. Define method signatures, acceptance criteria, edge cases, and non-goals before any design work begins.

**Key outputs**:
- Formal signatures for `index(origin, k)` and `search(query)`
- Edge cases: circular links, broken URLs, depth boundary, Wikipedia-only scope, resume after interrupt
- Explicit non-goals: no PageRank, no distributed systems, no external packages
- Acceptance criteria that downstream agents could verify

**Why first?** Prevents architecture and implementation agents from solving the wrong problem. Requirements must be locked before design begins.

---

### Agent 2 — Architecture Agent
**File**: `agents/architecture_agent.md`  
**Output**: `agent_outputs/architecture_output.md`

**Responsibility**: Design the module decomposition, data flow, storage format, concurrency model, and back-pressure mechanism. Produce a blueprint that the Crawler and Search agents implement against.

**Key decisions**:
- Module boundaries: `URLFrontier`, `HTTPFetcher`, `HTMLParser`, `Indexer`, `Storage`, `SearchEngine`, `BackPressureController`, `StatePersistence`, `CLI`
- Storage: 27 JSON shards partitioned by first letter (`a.data`–`z.data`, `other.data`); atomic writes via temp-file + `os.replace`
- Concurrency: Single-threaded main loop (simpler, avoids GIL thread-safety issues with shared sets)
- Back pressure: Three configurable limits — `max_queue_depth`, `max_rps`, `max_pages`
- Search-while-indexing: Eventual consistency via atomic shard writes; no locks on reads

**Why separate from requirements?** Architecture requires domain judgment (e.g., "is SQLite worth the complexity?"). Conflating it with requirements analysis risks premature decisions before the full scope is known.

---

### Agent 3a — Crawler Agent (parallel with 3b)
**File**: `agents/crawler_agent.md`  
**Output**: `agent_outputs/crawler_output.md`

**Responsibility**: Specify the URL frontier algorithm, deduplication strategy, HTTP fetching details, HTML parsing, incremental indexing, and checkpoint/resume protocol.

**Key decisions**:
- BFS via `deque`; depth tracked per task tuple `(url, origin, depth, attempts)`
- `discovered` set prevents re-enqueue; `visited` set prevents re-processing after fetch
- `urllib` for HTTP; bounded redirects (5 hops); exponential backoff on 5xx/429/timeout
- `html.parser` stdlib for link and text extraction; skip `<script>` and `<style>` content
- Unicode-aware tokenization (shared `tokenize.py`); 3-character minimum; stop-word filter
- Checkpoint every 100 pages or 60 seconds; state serialized to `db/crawl_state.json`
- Non-article Wikipedia namespaces (`Special:`, `Talk:`, `Category:`, `File:`, `Template:`, etc.) are filtered at URL validation time

---

### Agent 3b — Search Agent (parallel with 3a)
**File**: `agents/search_agent.md`  
**Output**: `agent_outputs/search_output.md`

**Responsibility**: Specify the inverted index schema, query parsing, intersection algorithm, ranking function, and search-while-indexing behavior.

**Key decisions**:
- Index schema: `term → {url → {frequency, origin, depth}}` within each shard file
- AND semantics: a URL must contain all query terms to appear in results
- Smallest-postings-first intersection: sort terms by posting list size, use smallest as pivot, intersect outward — reduces work for queries with rare terms
- Ranking: primary = sum of term frequencies; secondary = minimum depth; tertiary = lexicographic URL
- Top-50 results returned
- Search reads shards at query time with retry-on-partial-write; no coordination with the indexer required

**Why parallel with 3a?** Crawler and Search have no hard dependency on each other — both depend only on the Architecture output. Running them in parallel cut the design phase duration.

---

### Agent 4 — Reviewer Agent
**File**: `agents/reviewer_agent.md`  
**Output**: `agent_outputs/review_output.md`

**Responsibility**: Challenge all prior designs. Identify bottlenecks, race conditions, edge cases, and missing requirements. Propose mitigations. The Reviewer does not implement — it only critiques.

**Key findings and resolutions**:

| Finding | Resolution |
|---------|------------|
| ASCII-only regex tokenizer would miss non-ASCII Wikipedia content | Switched to Unicode-aware `[\w']` regex in shared `tokenize.py` |
| Thread-safety: Python `set` is not thread-safe under concurrent fetchers | Kept single-threaded loop; documented threading as optional future upgrade |
| 403 responses were being retried like transient errors | Removed 403 from retryable status codes — it is a permanent rejection |
| `os.replace` atomicity on Windows not verified | Confirmed atomic on NTFS; no change needed |
| `per_url` in search retained eliminated candidates after intersection | Added post-intersection pruning to free memory |
| Namespace pages (Special:, Category:, Talk:) not explicitly filtered | Added `_FILTERED_NAMESPACES` set to `is_wiki_article_url()` |
| Shard file size unbounded at scale | Documented as known limitation; deferred to production recommendation |

**Why a dedicated Reviewer?** A designer reviewing their own work has blind spots. A separate agent with the sole mandate to find flaws — without the pressure of also producing a solution — catches issues that the original agent would rationalize away.

---

### Agent 5 — Documentation Agent
**File**: `agents/documentation_agent.md`

**Responsibility**: Synthesize all agent outputs and the final implementation into the required deliverables: PRD, README, production recommendation, and this workflow document.

**Outputs**:
- `product_prd.md` — formal product requirements with acceptance criteria
- `README.md` — developer getting-started guide with CLI reference
- `recommendation.md` — production deployment recommendations
- `multi_agent_workflow.md` — this document

**Why last?** Documentation reflects the final, reviewed design. Writing it earlier would produce docs that contradict the implementation after Reviewer feedback is incorporated.

---

## Agent Interaction Map

```
Assignment Spec
      │
      ▼
[Agent 1: Requirements] ──► requirements_output.md
      │
      ▼
[Agent 2: Architecture] ──► architecture_output.md
      │
      ├──────────────────────┐
      ▼                      ▼
[Agent 3a: Crawler]    [Agent 3b: Search]     ← run in parallel
crawler_output.md      search_output.md
      │                      │
      └──────────┬───────────┘
                 ▼
      [Agent 4: Reviewer] ──► review_output.md
                 │
                 ▼
        Implementation
        (developer accepts/rejects reviewer findings)
                 │
                 ▼
      [Agent 5: Documentation] ──► PRD, README, recommendation.md, this file
```

---

## Key Decisions Made Through Agent Collaboration

### Conflict: Locking vs. lock-free search-while-indexing
- **Architecture** proposed locking shard files during writes for consistency
- **Search** objected: locks block the indexer and reduce crawl throughput
- **Reviewer** proposed atomic writes (temp → `os.replace`) as the resolution
- **Outcome**: Lock-free eventual consistency; search retries on partial JSON reads

### Conflict: Threading vs. single-threaded fetcher
- **Architecture** suggested a thread pool for fetchers to overlap I/O
- **Reviewer** flagged: Python `set` is not thread-safe; data corruption risk under concurrent writes to `visited`/`discovered`
- **Outcome**: Single-threaded by default; threading documented as an opt-in upgrade requiring `Queue.Queue` and locking

### Conflict: Namespace filtering scope
- **Crawler** filtered on the `/wiki/` path prefix only
- **Reviewer** identified that `Special:`, `Talk:`, `Category:`, `File:`, `Template:`, `Wikipedia:` etc. all match the prefix and were being crawled
- **Outcome**: `_FILTERED_NAMESPACES` frozenset added to `urls.py`; covers all 14 standard Wikipedia non-article namespaces

---

## Human Developer Role

The human developer's role in this workflow was to:
1. Provide the original assignment specification as input to Agent 1
2. Review each agent output and decide which findings to accept or defer
3. Make final implementation decisions when agents disagreed
4. Validate that the implemented code matched the accepted design
5. Accept or override Reviewer findings (e.g., shard compaction was deferred to the production recommendation rather than implemented)

The agents produced designs and critique; the human made the binding decisions.
