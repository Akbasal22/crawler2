# Requirements Agent

## Purpose
Transform the raw assignment specification into a structured, unambiguous functional requirements document. Identify all use cases, edge cases, acceptance criteria, and non-goals to guide downstream architecture and implementation.

## Inputs
- Assignment specification (Core Requirements + Scope + Multi-Agent Requirement)
- Technical constraints (Python, native HTTP/HTML parsing, Wikipedia-only)
- Scale assumptions (large-scale single-machine, no distributed systems)

## Outputs
**REQUIREMENTS.md** containing:
1. **Functional Requirements**
   - `index(origin: str, k: int) -> None`: Initiate crawl from URL to depth k
   - `search(query: str) -> List[(url, origin, depth)]`: Find relevant URLs by keyword frequency
   - Back pressure mechanism (max queue depth, rate limiting)
   - UI/CLI for initiating indexing, searching, viewing system state
   - Resume capability (checkpoint/restore without starting from scratch)

2. **Data Requirements**
   - Word frequency inverted index stored in `.data` files (a.data, p.data, etc.)
   - Metadata: (url, origin, depth) tuples
   - Per-URL: word frequency map

3. **Non-Functional Requirements**
   - Language: Python 3.8+
   - Framework constraints: Native HTTP, native HTML parsing (regex/basic DOM traversal)
   - No external crawlers (Scrapy, Selenium, etc.)
   - Target: localhost with simple file-based DB

4. **Edge Cases & Constraints**
   - Only crawl `https://en.wikipedia.org/wiki/*` URLs
   - Prevent duplicate crawls (visited URL deduplication)
   - Depth k: maximum hops from origin
   - Circular links (A → B → A)
   - Broken links (404, timeout, malformed URLs)
   - Large HTML files (streaming parse, memory limits)
   - Rate limiting to avoid DoS-like behavior

5. **Acceptance Criteria**
   - System crawls Wikipedia to depth k without revisiting
   - Search returns exact (url, origin, depth) triples
   - Query relevance = word frequency in document
   - System remains responsive during indexing (backpressure visible)
   - State can be saved and resumed
   - UI displays: crawl progress, queue depth, indexed page count, search input, results

## Constraints
- **Scope**: Wikipedia English pages only
- **Language**: Python 3.8+
- **No external crawlers**: Use urllib, http.client, native HTML parsing
- **Single machine**: No RPC, no distributed stores
- **Resume requirement**: Must checkpoint state

## Example Prompt
```
Analyze the assignment specification and create a requirements document that covers:
1. Explicit functional requirements with method signatures
2. Data model (what gets stored, how)
3. Edge cases (duplicate URLs, depth limits, broken links, circular refs)
4. Acceptance criteria (what "done" looks like)
5. Non-goals (what we explicitly won't do)

Ensure alignment with scope: Python, Wikipedia-only crawl, native parsing, no heavy frameworks.
```

## Review Criteria
- [ ] All acceptance criteria are testable
- [ ] Functional requirements include method signatures
- [ ] Edge cases are comprehensive (at least 8+ scenarios)
- [ ] Non-goals clarify what is NOT in scope
- [ ] Data model is unambiguous (what fields, formats)
- [ ] Constraints are specific (not vague)
- [ ] No contradictions between requirements
- [ ] Scope is limited to Wikipedia (no general web crawl)
