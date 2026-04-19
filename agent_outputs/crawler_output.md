# Crawler / Index Design Output

**Inputs**: [agent_outputs/requirements_output.md](requirements_output.md), [agent_outputs/architecture_output.md](architecture_output.md), [agents/crawler_agent.md](../agents/crawler_agent.md)

---

## 1. URL Frontier Algorithm

**Structures**

- `Deque[URLTask]` where `URLTask = (url: str, origin: str, depth: int)`.
- `visited: set[str]` canonical URL keys already **successfully scheduled or completed** (see lifecycle note below).
- Optional `inflight` set if using async/threaded fetch (MVP single-threaded: not required).

**BFS loop**

```
CRAWL(origin, k):
  frontier ← deque([(normalize(origin), origin, 0)])
  visited ← {normalize(origin)}
  while frontier not empty AND within MaxPages AND back_pressure_ok():
    url, seed_origin, depth ← frontier.popleft()
    if depth > k: continue
    wait_for_rate_limit()
    html, final_url, status ← FETCH(url)   # may redirect
    key ← normalize(final_url)
    if key not in scope_wiki(key): log skip; continue
    if key in visited and key != normalize(url):  # redirected to known page
        continue
    visited.add(key)
    text, links ← PARSE(html, final_url)
    INDEX_PAGE(text, key, seed_origin, depth)
    if depth == k: continue
    for each link in links:
      n ← normalize(link)
      if not is_wiki_article(n): continue
      if n not in visited:
        visited.add(n)
        if enqueue_allowed_by_backpressure():
          frontier.append((n, seed_origin, depth + 1))
    maybe_checkpoint()
```

**Lifecycle note**: We add to `visited` **at enqueue time** to prevent duplicate enqueue storms; if fetch fails permanently, URL remains visited to avoid hot-looping—optional **dead_visited** retry queue is out of MVP scope.

---

## 2. URL Normalization & Scope

**Wiki scope**: Netloc `en.wikipedia.org`, path starts with `/wiki/`, exclude `Special:`, `Talk:` namespaces if desired—MVP: allow all `/wiki/` titles; still drop obvious non-content file extensions if present.

**Normalization pipeline** (apply in order):

1. Parse with `urllib.parse` (`urlparse`, `urlunparse`).
2. Scheme `https`, lower **host** only (`en.wikipedia.org`).
3. **Do not** lowercase the **path** beyond what Wikipedia expects—keep case for title segment (case-sensitive distinction preserved).
4. Strip fragment `#...`.
5. Remove default port.
6. Percent-decode path cautiously; re-encode invalids.
7. For `.../wiki/index.php?title=Foo`, normalize to `https://en.wikipedia.org/wiki/Foo` when unambiguous; else keep original string.

**Relative links**: Resolve with `urllib.parse.urljoin(base, href)`.

---

## 3. HTTP Fetching

- **Library**: `urllib.request` or `http.client` (stdlib); optional `urllib3` if already allowed—prefer stdlib for “native” constraint.
- **Rate limit**: **5 RPS** → minimum **0.2s** spacing between request starts (single-threaded sleep / token bucket).
- **Timeout**: **10s** connect+read.
- **User-Agent**: `WikiCrawler/1.0 (educational; contact: local)` (customize in deployment).
- **Redirects**: Follow up to **5** hops; maintain `seen_redirect` set for loop detection; final URL drives normalization key.
- **Retries**: For timeout, connection error, HTTP **429**, **5xx** → up to **3** attempts with backoff **0.5s, 1s, 2s**.
- **Errors**: **4xx** (except 429) → log + skip page (no frontier re-enqueue).

---

## 4. HTML Parsing & Text Extraction

- **Parser**: `html.parser.HTMLParser` subclass **or** regex for `<a href>` extraction; hybrid allowed: regex for links, parser for text blocks.
- **Links**: Collect `href` from `<a>`; filter to wiki article candidates after resolution + normalization.
- **Text**: Prefer extracting from `<p>`, `<li>`, headings; drop `<script>`, `<style>`.
- **Entities**: Run `html.unescape` on text segments **before** tokenization.

---

## 5. Tokenization & Stop Words

- Lowercase.
- Split on non-alphanumeric (Unicode-aware if using `regex` module; MVP: ASCII `re` with `A-Za-z` plus apostrophe handling).
- Minimum token length **3**.
- **Stop words** (representative 60; expand to 100 in code constant):

```
a, about, after, all, also, an, and, any, are, as, at, be, because, been, before,
being, between, both, but, by, can, could, did, do, does, doing, down, during,
each, few, for, from, further, had, has, have, having, he, her, here, hers,
herself, him, himself, his, how, if, in, into, is, it, its, itself, just, me,
more, most, my, myself, no, nor, not, of, off, on, once, only, or, other, our,
ours, ourselves, out, over, own, same, she, should, so, some, such, than, that,
the, their, theirs, them, themselves, then, there, these, they, this, those,
through, to, too, under, until, up, very, was, we, were, what, when, where,
which, while, who, whom, why, will, with, you, your, yours, yourself
```

Indexer merges counts **per page URL** into shards as described in architecture output.

---

## 6. Incremental Indexing

After each successful page:

1. Build `dict[term, int]` frequencies for that document.
2. For each affected shard file:
   - Load existing JSON (empty dict if missing).
   - For each term, upsert `postings[url] = {frequency, origin, depth}` (if URL seen again—should not happen—sum frequencies).
3. Write via **temp + `os.replace`**.

---

## 7. Checkpoint / Resume

- **File**: `db/crawl_state.json` per architecture.
- **Frequency**: Every **100** indexed pages **or** **60s** elapsed since last checkpoint.
- **Content**: Serialize `frontier` (as list), `visited` (as sorted list for diff-friendly storage), crawl params (`origin`, `k`, limits), counters.
- **Resume**: On startup, if state exists and user chooses resume, load frontier + visited and continue; skip re-seeding origin if already visited.

---

## 8. Edge Cases

| Case | Handling |
|------|-----------|
| Circular links | `visited` prevents re-enqueue |
| Depth overflow | `depth > k` guard |
| Broken links | HTTP error → skip |
| Large pages | Stream parser where possible; cap stored raw HTML buffer (parse incrementally) |
| Non-ASCII | UTF-8 decode with replacement |
| Redirect outside wiki | Drop page; do not expand |

---

## 9. Required Handoff (AGENTS.MD)

### 1. Decision Summary

- **BFS deque** with **enqueue-time dedup**, **stdlib HTTP**, **hybrid parse**, **html.unescape** before tokens, **5 RPS / 10s timeout / 5 redirect cap**, **shard JSON indexer** with **atomic replace**, checkpoint **100 pages / 60s**.

### 2. Proposed Changes

- Search agent must copy **token regex**, **minimum length 3**, and **stop word list** (or shared module in implementation phase).

### 3. Risks

- Enqueue-time `visited` + skip-on-fail can **skip** pages that transiently failed; mitigated by retries but not infinite.
- JSON load/merge/write per page per shard set may be **slow** for vocabulary-heavy pages.

### 4. Open Questions

- Whether to track **per-URL fetch failures** separately for manual retry.
- Optional **robots.txt** handling (Wikipedia allows polite crawling; MVP may omit explicit robots parse).

### 5. Handoff

**To Search Agent**: Use normalization + tokenization rules here for query parsing. Assume postings schema in architecture output. Implement AND search over shards with ranking **sum frequency**, tie-break **lower depth**, `TOP_K = 50`. Account for atomic writes when reading shards.
