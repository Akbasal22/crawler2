# Crawl/Index Agent

## Purpose
Design the URL frontier, deduplication strategy, HTTP fetching pipeline, HTML parsing logic, and incremental indexing. Ensure efficient, resumable crawling without framework dependencies.

## Inputs
- ARCHITECTURE.md (module responsibilities, storage model, concurrency approach)
- REQUIREMENTS.md (edge cases: circular links, depth limits, Wikipedia-only)
- Constraints: Native HTTP/HTML parsing, no Scrapy/Selenium

## Outputs
**CRAWLER_DESIGN.md** containing:
1. **URL Frontier Algorithm**
   - Data structure: `Deque[URLTask]` where URLTask = (url, origin, depth)
   - BFS order: Process all URLs at depth d before depth d+1
   - Deduplication: `Set[url]` for visited URLs
   - Algorithm:
     ```
     CRAWL(origin, k):
       frontier = Deque([(origin, origin, 0)])
       visited = Set([origin])
       while frontier not empty AND load_ok():
         (url, origin, depth) = frontier.popleft()
         if depth > k:
           skip
         html = FETCH(url)          // HTTP call
         links = PARSE(html)        // Extract links
         words = EXTRACT_WORDS(html) // Index content
         INDEX(words, url, origin, depth)
         for link in links:
           if is_wikipedia(link) and link not in visited:
             frontier.append((link, origin, depth+1))
             visited.add(link)
     ```

2. **Deduplication**
   - Set-based check: `if url in visited: skip`
   - Normalize URLs: strip fragments, query params (consistency)
   - Example: `https://en.wikipedia.org/wiki/Penguin#Taxonomy` → `https://en.wikipedia.org/wiki/Penguin`

3. **HTTP Fetching**
   - Library: `urllib3` or native `http.client`
   - Rate limit: 1 request per 200ms (5 RPS) to respect Wikipedia
   - Timeout: 10 seconds per request
   - Follow redirects: True (up to 5 hops)
   - Headers: Set `User-Agent: WikiCrawler/1.0` (politeness)
   - Retry: Exponential backoff (0.5s, 1s, 2s) for transient failures
   - Error handling:
     - 4xx: Log, skip
     - 5xx / timeout: Retry 3x, then skip
     - Non-200 final: Log, skip

4. **HTML Parsing**
   - Library: `html.parser` (stdlib) or regex-based extraction
   - Extract links: Find all `<a href="...">` tags matching `https://en.wikipedia.org/wiki/*`
   - Extract text: Find `<p>`, `<h1>`, etc., strip HTML tags (regex or BeautifulSoup-minimal)
   - Word extraction:
     - Lowercase all
     - Split on non-alphanumeric
     - Filter: min length 3 chars, exclude stop words (a, the, is, etc.)
     - Example stop word list: 50-100 common English words

5. **Incremental Indexing**
   - As each page is fetched, immediately index to .data files
   - No batch processing: enables search-while-indexing
   - Thread-safe writes (if multi-threaded) or serialized writes

6. **Checkpoint/Resume**
   - State file: `db/crawl_state.json`
   - Save: (frontier, visited set, last processed URL, timestamp)
   - Resume: Load frontier, skip visited URLs, continue from queue
   - Frequency: After every 100 URLs or every 60 seconds

7. **Edge Case Handling**
   - **Circular links**: Avoided by visited set
   - **Depth limit**: Check `if depth > k` before processing
   - **Broken links**: Handled by HTTP error codes (skip)
   - **Non-ASCII**: Decode UTF-8, handle gracefully
   - **Large pages**: Stream parse (no full load in memory—process lines incrementally)
   - **Link extraction challenges**:
     - Relative links: Convert to absolute (e.g., `/wiki/X` → `https://en.wikipedia.org/wiki/X`)
     - Query params: Strip for deduplication
     - Anchors: Remove fragment identifiers

## Constraints
- No Scrapy, Selenium, or heavy frameworks
- Python 3.8+ only: `urllib3 / http.client`, `html.parser` / regex
- Wikipedia-only: Enforce URL pattern check
- Resumable: Checkpoint every N URLs

## Example Prompt
```
Design the crawler pipeline for a single-machine Wikipedia crawler:
1. BFS frontier with efficient deduplication
2. Native HTTP fetching with rate limiting (5 RPS)
3. HTML parsing to extract links and text (no Scrapy)
4. Word tokenization, stop word filtering, frequency tracking
5. Incremental indexing per-page to .data files
6. Checkpoint/resume capability

Address: How do you normalize URLs? How do you handle redirects? 
How do you extract relative links? How do you avoid infinite loops?
What happens at the depth limit?
```

## Review Criteria
- [ ] URL frontier algorithm clearly defined (BFS, deduplication, depth tracking)
- [ ] Deduplication logic handles URL normalization
- [ ] HTTP fetcher includes rate limiting (5 RPS max) and retries
- [ ] HTML parser avoids frameworks (native html.parser / regex)
- [ ] Stop word list is defined (at least 50 common words)
- [ ] Checkpoint format and resume logic are clear
- [ ] Edge cases are addressed: circular links, depth limits, broken links, non-ASCII
- [ ] Relative link conversion is specified
- [ ] No external crawlers used (verify library list)
- [ ] Incremental indexing (no batching) enables search-while-indexing
