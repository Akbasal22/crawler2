# Reviewer/Critic Agent

## Purpose
Challenge and review all preceding designs. Identify bottlenecks, race conditions, scaling limits, failure modes, and complexity issues. Provide constructive recommendations.

## Inputs
- REQUIREMENTS.md
- ARCHITECTURE.md
- CRAWLER_DESIGN.md
- SEARCH_DESIGN.md
- Implementation progress (code review, if available)

## Outputs
**REVIEW_FINDINGS.md** containing:
1. **Bottleneck Analysis**
   - Potential memory issues:
     - Frontier queue size (can reach 1M+ URLs)? Does it fit in RAM?
     - Visited set (1M+ URLs)? Memory impact?
     - .data files loaded in memory during search? Can they get large?
   - I/O bottlenecks:
     - HTTP fetch rate limited to 5 RPS: is this a bottleneck vs. parsing/indexing?
     - Disk I/O for .data writes: sync or async? Can it block crawler?
   - CPU bottlenecks:
     - HTML parsing per page: regex vs. html.parser performance tradeoff?
     - Word tokenization + stop word filtering: per-word operations add up?

2. **Race Conditions & Concurrency Issues**
   - If multi-threaded fetcher:
     - Frontier queue: Thread-safe? (deque is thread-safe, but check frontier mutations)
     - Visited set: Thread-safe mutations? (sets are NOT thread-safe in Python—need locks)
     - .data file writes: Can multiple threads write simultaneously? (File corruption risk)
   - If single-threaded:
     - Blocking HTTP calls: Does blocking network I/O prevent responsive UI?
   - Recommendation:
     - Consider Queue.Queue for thread-safe frontier
     - Serialized .data writes (one writer, multiple readers)
     - Or async I/O (asyncio) instead of threads

3. **Failure Mode Analysis**
   - **Mid-crawl interruption**: 
     - Checkpoint must preserve: frontier queue, visited set, partial .data files
     - Risk: Resume skips unprocessed frontier items? (Acceptable if consistent)
   - **Corrupted .data file**:
     - Mitigation: Write to temp, atomic rename
     - Risk: If rename fails mid-operation, partial file persists
   - **Network transients during indexing**:
     - Crawler retries 3x then skips: could lose valuable links
     - Tradeoff: Completeness vs. robustness (acceptable for large crawl)
   - **Disk full**:
     - .data files can grow unbounded—no size cap discussed
     - Recommendation: Track .data file sizes, warn user

4. **Complexity & Scalability Issues**
   - **URL frontier with 1M+ URLs**:
     - Deque in memory: ~100-200 bytes per URL = 100-200 MB RAM
     - Acceptable on modern machines, but not optimal
     - Recommendation: Could be improved with SQLite frontier for very large crawls
   - **Visited set with 1M+ URLs**:
     - Set of strings: ~50 bytes per URL = 50 MB RAM
     - Acceptable
   - **Word-frequency index size**:
     - Vocabulary: 100k-1M unique words possible in Wikipedia
     - .data files: Could reach 100s of MB each
     - Recommendation: Consider bloom filters for "word exists" checks if memory constrained
   - **Search latency**:
     - Load .data files into memory per query: 100-1000 ms per search
     - Acceptable for UI, not real-time
     - Recommendation: Keep index hot in memory between queries

5. **Edge Cases Not Addressed**
   - **Wikipedia session cookies**: Some Wikipedia pages require cookies
     - Risk: Crawler may fail on protected pages
     - Recommendation: Add cookie jar management
   - **URL redirects (301, 302)**:
     - Design says "follow redirects up to 5 hops"—is this enforced?
     - Risk: Infinite redirect chains (loop detection needed)
     - Recommendation: Track redirect chain, abort if > 5 hops
   - **URL normalization incomplete**:
     - Design doesn't cover: case sensitivity (Wikipedia is case-sensitive for wiki names!)
     - Risk: /wiki/Penguin vs. /wiki/penguin treated as different URLs
     - Recommendation: Preserve case for Wikipedia namespaces
   - **HTML encoding issues**:
     - Non-ASCII in HTML entities: `&nbsp;`, `&aacute;` not decoded?
     - Risk: Word tokenization breaks on entities
     - Recommendation: Decode HTML entities before tokenization

6. **Performance Recommendations**
   - **HTTP Fetching**:
     - 5 RPS is conservative but safe for Wikipedia
     - Could parallel-fetch with thread pool (e.g., 2-3 threads) if approved
   - **Parsing**:
     - html.parser is slow; regex-based extraction faster for simple link extraction
     - Recommendation: Benchmark both; regex likely wins for Wikipedia structure
   - **Indexing**:
     - Appending to .data files: Load, merge, write (inefficient)
     - Recommendation: Use JSON lines format (one entry per line) for append-only writes
   - **Search**:
     - Loading .data files every query is wasteful
     - Recommendation: Keep hot .data files in memory, lazy-load others

7. **Specific Risks to Test**
   - [ ] 100k+ page crawl: Does visited set/frontier consume too much RAM?
   - [ ] Simultaneous search + indexing: Are there file read/write conflicts?
   - [ ] Interruption at 50% completion: Does resume correctly restore state?
   - [ ] 10-word query: Does search latency remain acceptable?
   - [ ] Network failure mid-crawl: Does retry logic work? Does state corrupt?

## Constraints for Review
- Single machine resources: Max ~4 GB RAM typical
- Wikipedia rate limits: 5 RPS is conservative; OK to be strict
- No external libraries for crawling: So, accept performance tradeoffs

## Example Prompt
```
Review the system design for:
1. Memory bottlenecks (queue, visited set, .data file sizes for 1M+ URLs)
2. Race conditions (if multi-threaded: visited set safety, .data file writes)
3. Failure modes (mid-crawl interruption, corrupted files, network transients)
4. Scalability limits (what breaks at 100k, 1M pages?)
5. Missing edge cases (redirects, HTML entities, Wikipedia case sensitivity)
6. Performance risks (are .data files loaded too often? Is regex parsing fast enough?)

For each issue, provide:
- Risk description
- Probability (low/medium/high)
- Mitigation or design recommendation
- Priority (must fix / nice to have)
```

## Review Criteria
- [ ] At least 5 bottlenecks identified with quantification
- [ ] Race conditions explicitly called out (if applicable)
- [ ] Failure modes include recovery paths
- [ ] Scalability analysis for 1M-page crawl
- [ ] Missing edge cases documented
- [ ] Each issue includes a risk level + mitigation
- [ ] Recommendations are actionable (not vague)
- [ ] Tradeoffs between completeness, performance, complexity are acknowledged
