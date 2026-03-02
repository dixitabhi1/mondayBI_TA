# Decision Log - Monday.com BI Agent

## 1) Goal and Constraints
The assignment objective was to build a founder-level BI agent over messy business data in monday.com, with live query-time API access, visible tool traces, and no evaluator setup burden.

Primary constraints:
- Time-boxed technical assignment
- Must support cross-board analysis (Deals + Work Orders)
- Must handle inconsistent data quality
- Must expose action visibility during query processing

## 2) Tech Stack Decisions
### Backend: FastAPI (Python)
Rationale:
- Rapid iteration for API-first systems
- Strong typing and validation via Pydantic
- Good fit for deterministic analytics + structured JSON output

### Deployment: Hugging Face Spaces (Docker)
Rationale:
- Public hosted endpoint suitable for reviewer access
- Simple CI-style deployment via git push
- Stable base for Swagger/OpenAPI sharing

### Frontend: Vercel-hosted app
Rationale:
- Fast public delivery
- Good UX for assignment demo (dashboard + assistant)
- Decoupled from backend for independent validation

## 3) Data Integration Strategy
The system uses live monday.com GraphQL calls on every `/chat` request.
No preload cache layer was added to maintain assignment compliance.

Boards:
- Deals board
- Work Orders board

Integration flow:
1. Fetch both boards live
2. Normalize and clean rows
3. Compute KPI/BI metrics
4. Generate intent-specific summary
5. Return structured payload + trace

## 4) Data Resilience Decisions
Observed issue:
Imported boards had different monday column IDs than expected.

Fix:
- Switched parsing from fixed IDs to normalized column-title mapping
- Kept legacy ID fallback for compatibility
- Added safe parsers for missing dates and numerics
- Emitted caveats when data quality affects metrics

Impact:
Responses moved from mostly `Unknown/0` to meaningful live metrics.

## 5) Query Understanding Decisions
Observed issue:
Initial summaries were same for every question.

Fix:
- Added deterministic intent routing (`pipeline`, `sector`, `execution`, `assistant`, `general`)
- Added focused response generators per intent

Impact:
Different query types now return context-appropriate answers.

## 6) RAG and Relevance Control
Observed issue:
Irrelevant prompts still triggered BI summaries.

Fix:
- Added lightweight RAG-like retrieval over computed BI context chunks
- Added domain guard to reject out-of-scope questions politely
- Exposed retrieval step in trace for transparency

Impact:
System now handles non-BI prompts safely while staying deterministic.

## 7) Reliability and Observability
Added:
- Structured response contract (`summary`, `kpis`, `charts`, `caveats`, `trace`, metadata)
- Request metadata (`request_id`, `timestamp_utc`, `latency_ms`)
- Health endpoints (`/health`, `/health/deps`)
- Validation error handling and dependency error handling
- Basic per-IP burst limiter

Impact:
Improved production behavior and reviewer confidence.

## 8) Forecast and Tenant-Like Support
Added in a no-auth model (to avoid TA over-complexity):
- Forecast KPIs (`forecast_next_90d_revenue`, `forecast_next_90d_deals`) from recent run-rate
- Optional board override headers:
  - `x-deals-board-id`
  - `x-work-orders-board-id`

Impact:
Improved extensibility and demo usefulness without adding authentication complexity.

## 9) Tradeoffs
- Deterministic analytics chosen over LLM-heavy generation for reliability and explainability.
- In-memory rate limiting used for simplicity; distributed limiter omitted due to assignment scope.
- Lightweight retrieval used instead of full vector DB to stay fast and maintainable in TA timeline.

## 10) Future Improvements
- Role-based auth and proper tenant isolation
- Persistent telemetry and audit logs
- Stronger forecasting model (seasonality + confidence bounds)
- Persistent conversation memory with privacy controls
- Automated tests and load tests

## 11) Final Deliverables
- Public frontend URL
- Public backend + Swagger/OpenAPI
- Live monday-connected BI agent
- Visible tool/action traces
- Source repository and Dockerized deployment
- This decision log
