# Search Agent

## Purpose
Design the query parsing, inverted index structure, and ranking algorithm. Ensure queries run efficiently while indexing is active, returning frequency-ranked results.

## Inputs
- ARCHITECTURE.md (storage model: .data files partitioned by first letter)
- CRAWLER_DESIGN.md (incremental indexing pipeline, word extraction)
- REQUIREMENTS.md (relevance = word frequency)

## Outputs
**SEARCH_DESIGN.md** containing:
1. **Inverted Index Structure**
   - File format: JSON or Pickle in `db/{letter}.data`
   - Partition key: First letter of word (a.data, b.data, ..., z.data, 0-9.data)
   - File schema:
     ```json
     {
       "penguin": {
         "url1": {
           "frequency": 12,
           "origin": "https://en.wikipedia.org/wiki/Penguin",
           "depth": 0
         },
         "url2": {
           "frequency": 5,
           "origin": "https://en.wikipedia.org/wiki/Penguin",
           "depth": 1
         }
       },
       "emperor": {
         ...
       }
     }
     ```
   - Key: word (lowercased)
   - Value: Dict of URLs → {frequency, origin, depth}

2. **Query Parsing**
   - Input: User query string (e.g., "penguin emperor")
   - Process:
     - Lowercase
     - Split on whitespace
     - Filter: each word length >= 3 chars, not in stop word list
     - Multiple words: Treat as AND (all words must appear in a URL)
   - Output: List of search terms

3. **Search Algorithm**
   - Algorithm:
     ```
     SEARCH(query):
       terms = PARSE_QUERY(query)
       first_term = terms[0]
       letter = first_term[0]
       index = LOAD_FILE(f"db/{letter}.data")
       
       results = {}
       for term in terms:
         term_letter = term[0]
         term_index = LOAD_FILE(f"db/{term_letter}.data")
         for url in term_index.get(term, {}):
           if term == terms[0]:  // Initialize with first term
             results[url] = term_index[term][url]
           else:
             // Intersect with subsequent terms
             if url in results:
               results[url]["combined_frequency"] += term_index[term][url]["frequency"]
       
       // Sort by combined frequency, then by depth (shallower first)
       ranked = sorted(results.items(), 
                      key=lambda x: (-x[1]["combined_frequency"], x[1]["depth"]))
       
       return [(url, origin, depth) for (url, {origin, depth, ...}) in ranked[:TOP_K]]
     ```

4. **Ranking**
   - **Primary**: Combined word frequency (sum across all query terms)
   - **Secondary**: Depth (shallower URLs ranked higher)
   - **Tertiary**: Origin preservation (Triples maintain origin URL)
   - Top-K: Return first 50 results

5. **Search While Indexing**
   - Implementation:
     - No locks: Query reads latest snapshot of .data files
     - Eventual consistency: New pages appear in results as indexing advances
     - Partial results: If a .data file is being written, read stale version
   - Handling file locks:
     - Use atomic writes (write to temp, then rename)
     - Or: Tolerate stale reads during indexing

6. **Multi-Word Query Handling**
   - AND semantics: URL must contain ALL query terms
   - Frequency: Sum frequencies of all matching terms for that URL
   - Example:
     - Query: "penguin emperor"
     - URL contains both: "penguin" (frequency 10) + "emperor" (frequency 5) = combined 15
     - URL contains only one: Exclude from results

7. **Edge Cases**
   - **Single character word**: Filtered out (min length 3)
   - **Unknown word**: No .data file or no entries → empty result
   - **Empty query**: Return nothing or top global frequency words
   - **Special characters**: Stripped during query parsing
   - **Stop words**: Filtered out
   - **Case insensitivity**: All words lowercased

8. **Performance Optimization**
   - Lazy loading: Only load .data files for query terms (not all)
   - Memory: Keep index in memory during session, reload per query
   - Caching: Optional—cache last N queries
   - Indexing frequency: .data files updated after every page, so newest data always available

## Constraints
- Frequency-based relevance only (no TF-IDF, PageRank, etc.)
- Result format: (url, origin, depth) triples
- Top-K: Return up to 50 results
- Multi-letter .data files (a.data, p.data, etc.)
- No external search engines (build bespoke)

## Example Prompt
```
Design a query engine for a multi-file inverted index:

1. Index structure: Partition words by first letter into .data files
2. Query: Parse user input, filter stop words, AND semantics for multiple words
3. Retrieval: Load only relevant .data files, find matching URLs
4. Ranking: Primary by combined word frequency, secondary by depth
5. Results: Return (url, origin, depth) triples, top 50

Consider: How do you intersect multiple query terms efficiently?
How does search work while indexing is active?
How do you handle word/URL not found cases?
What's your stop word list?
```

## Review Criteria
- [ ] Index file format is unambiguous (JSON/Pickle schema)
- [ ] Partitioning strategy clear (first letter → file)
- [ ] Query parser handles multi-word AND queries
- [ ] Ranking logic prioritizes frequency, then depth
- [ ] Search-while-indexing approach is described (no locks? atomic writes?)
- [ ] Edge cases covered: unknown words, single-char words, special characters
- [ ] Performance is assessed (lazy loading? memory limits?)
- [ ] Result format matches spec: (url, origin, depth)
- [ ] Top-K limit is enforced
- [ ] No external search libraries (verify against design)
