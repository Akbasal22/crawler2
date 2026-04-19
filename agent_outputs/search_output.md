# Search Design Output

**Inputs**: [agent_outputs/architecture_output.md](architecture_output.md), [agent_outputs/crawler_output.md](crawler_output.md), [agents/search_agent.md](../agents/search_agent.md)

---

## 1. Inverted Index Structure (confirmed)

- **Files**: `db/a.data` … `db/z.data` plus `db/other.data` for terms not starting with ASCII a–z.
- **Encoding**: UTF-8 JSON object per file.
- **Key**: Lowercased term string.
- **Value**: Map `url → { "frequency": int, "origin": str, "depth": int }`.

This matches the architecture schema and crawler upsert behavior.

---

## 2. Query Parsing

**Pipeline** (must mirror crawler token rules):

1. Lowercase query string.
2. Strip leading/trailing whitespace; collapse internal whitespace.
3. Remove characters outside `[a-z0-9']` by splitting on non-alphanumeric (same class as crawler MVP).
4. Drop tokens with length `< 3`.
5. Remove stop words using the **same list** as [crawler_output.md](crawler_output.md).
6. If no terms remain → return **empty list** (document in UI: “No searchable terms”).

**Semantics**: Multiple terms use **AND**: URL must contain **all** terms with nonzero frequency in that document.

---

## 3. Retrieval Algorithm

For query terms `t1..tn` (n ≥ 1):

1. Determine shard file(s) `S(ti)` for each term.
2. For each distinct shard path, load JSON **at most once** per query (cache within the `search` call).
3. Let `P1` be postings map for `t1`: `url → meta`.
4. For each additional term `ti`, intersect URLs:

```
candidates ← keys(P1)
for ti in t2..tn:
    Pi ← postings for ti in shard S(ti)
    candidates ← { u for u in candidates if u in Pi }
```

5. For each surviving URL `u`, compute:

```
score_freq ← sum( Pi[u].frequency for each term ti )
tie_depth ← min( Pi[u].depth )   # shallower is better
origin ← P1[u].origin            # canonical origin from first term's record (should match across terms)
```

If metadata mismatches across terms (different origin string)—**assert in dev**; in prod pick P1’s origin but log once.

---

## 4. Ranking

1. **Primary**: Higher `score_freq` wins.
2. **Secondary**: Lower `tie_depth` wins (closer to seed).
3. **Tertiary** (optional stability): Lexicographic URL ascending.

**TOP_K**: Return **50** triples `(url, origin, depth)` where `depth` is `tie_depth` as defined above (or depth from first term if identical frequencies—document: use **minimum depth across matching terms**).

---

## 5. Search While Indexing

- Readers open shard files with shared read mode.
- Writers use **atomic replace**; reader handles rare partial read:
  - Catch `JSONDecodeError`, `PermissionError` → **sleep 10–20ms, retry ≤3**.
- No file locks in MVP.

**Optional optimization**: In-process LRU cache of shard path → `(mtime, parsed_dict)` invalidated when `os.path.getmtime` changes.

---

## 6. Edge Cases

| Scenario | Behavior |
|----------|-----------|
| Unknown word / empty shard | Term missing → AND yields **no results** |
| Single-character or short tokens | Removed in parser |
| Special characters | Stripped by tokenization |
| Mixed case input | Lowercased |
| Hyphenated words | Split if regex treats `-` as delimiter—acceptable MVP |

---

## 7. Complexity Notes

- Per query: O(Σ |postings(term)|) for intersection; acceptable for homework scale.
- Disk: One JSON parse per distinct shard touched (≤ number of query terms).

---

## 8. Required Handoff (AGENTS.MD)

### 1. Decision Summary

- **AND** semantics over **lowercased** tokens with shared **stop list** and **len≥3**; **sum of frequencies** ranking with **min-depth** tie-break; **top 50**; **retry read** on partial JSON during writes.

### 2. Proposed Changes

- Implementation should factor **shared tokenization/stopwords** module used by both crawler and search.

### 3. Risks

- AND intersection can hide results if one term is ultra-common—acceptable per assignment frequency model.
- Min-depth tie-break may diverge from “depth of match” if multiple paths; still a deterministic rule.

### 4. Open Questions

- Whether to expose **OR** mode in UI (non-goal for now).
- Whether to use **sqlite** for postings if JSON parse becomes hot spot (deferred).

### 5. Handoff

**To Reviewer Agent**: Evaluate thread safety, JSON R/W races, scalability of visited/frontier JSON, and tokenizer parity between crawl and query. Reference filenames: `requirements_output.md`, `architecture_output.md`, `crawler_output.md`, `search_output.md`.
