# Agents

This project was developed using a multi-agent workflow where each agent had a distinct role in the design process. Agent definition files live in `/agents`; their outputs live in `/agent_outputs`.

| Agent | File | Role |
|-------|------|------|
| **Requirements** | `agents/requirements_agent.md` | Translated the raw assignment spec into unambiguous functional requirements, method signatures, edge cases, and acceptance criteria. First in the pipeline — nothing else starts until requirements are locked. |
| **Architecture** | `agents/architecture_agent.md` | Designed module boundaries, data flow, storage format (27 JSON shards), concurrency model (single-threaded), and back-pressure mechanism. Produced the blueprint all other agents implemented against. |
| **Crawler** | `agents/crawler_agent.md` | Specified the BFS frontier algorithm, URL deduplication, HTTP fetching with rate limiting and retries, HTML parsing, incremental indexing, and checkpoint/resume protocol. |
| **Search** | `agents/search_agent.md` | Specified the inverted index schema, AND query semantics, smallest-postings-first intersection, frequency-based ranking, and search-while-indexing behavior. Ran in parallel with the Crawler agent. |
| **Reviewer** | `agents/reviewer_agent.md` | Challenged all prior designs. Identified issues such as missing namespace filtering, incorrect 403 retry behavior, and thread-safety risks. Its findings were incorporated before implementation. |
| **Documentation** | `agents/documentation_agent.md` | Synthesized all agent outputs into the final deliverables: `product_prd.md`, `README.md`, `recommendation.md`, and `multi_agent_workflow.md`. |
