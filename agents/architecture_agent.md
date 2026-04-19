# Architecture Agent

## Purpose
Design the overall system architecture including module boundaries, data flow, concurrency model, storage strategy, and back pressure mechanism. Ensure the design is scalable on a single machine and resilient to failure.

## Inputs
- REQUIREMENTS.md (from Requirements Agent)
- Scope: Python, native HTTP/HTML, Wikipedia-only, .data file storage
- Scale: Large crawl, single machine, must handle back pressure

## Outputs
**ARCHITECTURE.md** containing:
1. **Module Decomposition**
   - `URLFrontier`: Manages crawl queue (BFS, deduplication, depth tracking)
   - `HTTPFetcher`: Handles Wikipedia URLs, rate limiting, timeouts
   - `HTMLParser`: Extracts links and text (native regex/BeautifulSoup-light)
   - `Indexer`: Builds word-frequency inverted index, writes .data files
   - `SearchEngine`: Queries index by word frequency, returns triples
   - `Storage`: File-based .data persistence (one file per first letter)
   - `BackPressure`: Queue depth monitor, rate limiter, load shedding logic
   - `UI/CLI`: Flask or simple CLI interface
   - `StatePersistence`: Checkpoint/restore crawl state

2. **Data Flow Diagram**
   ```
   User Input (origin, k) → URLFrontier → HTTPFetcher → HTMLParser 
   → Indexer → Storage (.data files) → SearchEngine → UI Results
   ```

3. **Storage Model**
   - **Index Files**: `db/a.data`, `db/p.data`, ..., `db/z.data`, `db/0-9.data`
   - **File Format**: JSON or Pickle with structure:
     ```json
     {
       "word": { 
         "url1": {"frequency": 5, "origin": "seed_url", "depth": 2},
         "url2": {"frequency": 3, "origin": "seed_url", "depth": 1}
       }
     }
     ```
   - **State File**: `db/crawl_state.json` (visited URLs, frontier queue, depth map)

4. **Concurrency Model**
   - Single-threaded with a main event loop (simplicity > granular concurrency)
   - OR: Multi-threaded fetcher pool + queue-based pipeline (if high I/O wait)
   - Rationale: Wikipedia rate limits + single machine resources = sequential sufficient
   - Thread-safe queue for URL frontier (if multi-threaded)

5. **Back Pressure Mechanism**
   - MaxQueueDepth: Stop enqueueing if |frontier| > 10,000
   - MaxRPS: Rate limit to ~5 requests/sec per Wikipedia guidelines
   - MaxPages: Configurable absolute cap (e.g., 100,000 pages max)
   - Behavior: When limit hit, pause indexing, expose in UI, allow user to adjust

6. **Failure & Recovery**
   - Periodic checkpoint (every N urls or time-based)
   - Resume: Load state from checkpoint, skip visited URLs
   - Network failures: Retry with exponential backoff (up to 3 attempts)
   - Parse failures: Log, skip URL, continue

7. **Search-While-Indexing**
   - Query latest .data files on disk (no lock, eventual consistency)
   - New results appear as pages are indexed

## Constraints
- Python 3.8+
- Single machine (no coordination overhead)
- Back pressure must be visible in UI
- Resume-able: Always save checkpoint state
- Native HTTP/HTML (no frameworks like Scrapy)

## Example Prompt
```
Design a scalable single-machine system for:
1. Managing a large crawl queue with BFS and deduplication
2. Rate-limited Wikipedia fetching
3. File-based inverted index storage (partitioned by first letter)
4. Back pressure: queue depth + rate limiting
5. Search while indexing (eventual consistency)
6. Checkpoint/restore for interruption recovery

Consider concurrency tradeoffs, queue depth limits, and how the indexer writes to .data files.
Assume large scale (100k+ pages) but single machine resources.
```

## Review Criteria
- [ ] Module boundaries are clear (low coupling, high cohesion)
- [ ] Data flow is acyclic and well-defined
- [ ] Storage model specifies exact file format (JSON/Pickle)
- [ ] Back pressure mechanism includes concrete limits (queue depth, RPS, absolute cap)
- [ ] Concurrency model is justified (why serial vs. threaded?)
- [ ] Checkpoint/restore strategy handles all state (frontier, visited, partial indexes)
- [ ] Search-while-indexing is feasible without locks
- [ ] Single-machine constraints are acknowledged
- [ ] No external crawler frameworks (native HTTP/HTML only)
