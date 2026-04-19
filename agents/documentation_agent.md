# Documentation Agent

## Purpose
Synthesize all agent outputs into polished, implementation-ready documentation. Produce PRD, README, recommendations, and multi-agent workflow summary for stakeholders and developers.

## Inputs
- REQUIREMENTS.md (Requirements Agent)
- ARCHITECTURE.md (Architect Agent)
- CRAWLER_DESIGN.md (Crawl/Index Agent)
- SEARCH_DESIGN.md (Search Agent)
- REVIEW_FINDINGS.md (Reviewer Agent)
- Implementation code (for validation)

## Outputs
1. **product_prd.md**
   - Executive summary (2-3 paragraphs)
   - Functional requirements with acceptance criteria
   - Technical specifications (Python, native HTTP/HTML, Wikipedia-only)
   - Data model and schemas
   - API reference (index(), search(), UI endpoints)
   - Non-functional requirements (performance, scalability, availability)
   - Success metrics (crawl depth, search latency, resumability)

2. **readme.md**
   - Project overview
   - Installation & setup instructions
   - Quick start: How to run a crawl, how to search
   - System architecture diagram (ASCII or Mermaid)
   - Configuration (rate limits, queue depth, .data file location)
   - Known limitations
   - Troubleshooting guide

3. **recommendation.md**
   - 1-2 paragraphs on production deployment
   - Considerations for scale-up (multiple machines, caching, monitoring)
   - Database alternatives (SQLite for frontier vs. in-memory)
   - Deployment architecture (cloud vs. on-prem)
   - Monitoring & alerting recommendations
   - Security considerations (rate limiting, resource limits)

4. **multi_agent_workflow.md**
   - Overview of 6-agent approach
   - Agent responsibilities summary table
   - Workflow timeline (how agents interacted to reach final design)
   - Key design decisions and rationales
   - How design addresses spec requirements
   - Trade-offs made during collaboration

## Constraints
- Clear, non-technical for PMs; implementation-ready for engineers
- All docs must reference agent outputs
- Docs must be actionable (not abstract)
- Include concrete examples where possible
- Highlight multi-agent collaboration points

## Example Prompt (Orchestrated Across Docs)

### For product_prd.md:
```
Create a professional PRD that:
1. Summarizes the system in 3 paragraphs
2. Lists all functional requirements with method signatures
3. Defines data models (URL triples, .data file schemas)
4. Includes acceptance criteria (crawl to depth k, frequency-ranked search, resumable)
5. Specifies success metrics (e.g., "Search returns results within 1 second")

Use language suitable for CEO + engineers. Reference REQUIREMENTS.md for details.
```

### For readme.md:
```
Create a developer-friendly README that:
1. Explains what the crawler/search system does (1 paragraph)
2. Provides step-by-step install & run instructions
3. Includes a system architecture diagram (ASCII or Mermaid)
4. Shows example CLI commands: 
   - crawl(origin="https://en.wikipedia.org/wiki/Penguin", k=2)
   - search("polar bear")
5. Documents configuration (rate limits, .data file location)
6. Lists known limitations and troubleshooting tips

Use ARCHITECTURE.md for module descriptions.
```

### For recommendation.md:
```
Write 1-2 paragraphs on production deployment covering:
1. Current single-machine design scaling limits (when to upgrade)
2. Bottlenecks identified in REVIEW_FINDINGS.md and mitigation
3. Deployment architecture recommendations (e.g., Redis queue, SQLite frontier)
4. Monitoring/alerting (queue depth, fetch latency, .data file size)
5. Security (rate limiting, resource limits, authentication for UI)

Assume reader is an infrastructure architect.
```

### For multi_agent_workflow.md:
```
Document the multi-agent process that created this system:
1. Agent lineup (6 agents, responsibilities, outputs)
2. Workflow stages:
   - Stage 1: Requirements Agent defines spec
   - Stage 2: Architect reviews requirements, designs modules
   - Stage 3: Crawl/Index + Search agents detail their domains
   - Stage 4: Reviewer challenges design, flags risks
   - Stage 5: Documentation agent synthesizes outputs
3. Key decisions and their rationales:
   - Why BFS + deduplication? (Efficiency, avoid infinite loops)
   - Why .data files per letter? (Reduce file size, enable parallel reads)
   - Why frequency-based ranking? (Simple, interpretable, spec-compliant)
4. How design addresses spec requirements (mapping)
5. Trade-offs: Completeness vs. single-machine constraints

Use this to demonstrate multi-agent collaboration.
```

## Review Criteria (for Generated Docs)
**product_prd.md:**
- [ ] Executive summary is clear to non-technical reader
- [ ] All functional requirements include method signatures
- [ ] Data models are unambiguous (schemas with examples)
- [ ] Acceptance criteria are testable
- [ ] Success metrics are concrete (latency, throughput, etc.)

**readme.md:**
- [ ] Installation takes < 5 minutes
- [ ] Quick start examples are copy-paste ready
- [ ] Architecture diagram is understandable
- [ ] Configuration section covers key limits
- [ ] Troubleshooting addresses common issues

**recommendation.md:**
- [ ] Identifies current scaling limits (e.g., "1M-page crawl on 8GB RAM")
- [ ] Deployment options are concrete (Redis queue, SQLite, etc.)
- [ ] Monitoring metrics are actionable (which to alert on?)
- [ ] Security is addressed (not ignored)
- [ ] Recommendations have rationale

**multi_agent_workflow.md:**
- [ ] Agent responsibilities are clear and distinct
- [ ] Workflow stages show explicit collaboration points
- [ ] Design decisions are traced back to agent + rationale
- [ ] Demonstrates how multiple agents avoided bottlenecks / conflicts
- [ ] Maps design features to spec requirements
- [ ] Trade-offs are transparent

## Success Criteria for This Agent
- Docs are immediately usable (not placeholders)
- Synthesis is cohesive (no contradictions across docs)
- Multi-agent collaboration is visible in workflow doc
- All agent outputs are cited / integrated
