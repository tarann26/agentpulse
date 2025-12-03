# AgentPulse

## Concept

AgentPulse is a distributed observability and automated testing platform for LLM-based agent workflows. It ingests OpenTelemetry-compatible execution traces from AI agents, detects performance anomalies using statistical time-series analysis, automatically generates regression test suites by mining historical interaction logs, and exposes a REST metrics API with SLA monitoring and alerting. Engineering teams get deep operational visibility into their agentic systems — identifying latency regressions, error spikes, and quality degradation before they reach customers.

## Why This Fits the Role

Salesforce is centering its roadmap on Agentforce and agentic AI. This project demonstrates exactly the backend cloud engineering skills the role requires — scalable distributed systems, OOP design, SQL data modeling, and rigorous automated testing — while directly addressing the desired skills around AI tooling experience and telemetry-driven operational excellence. It shows a candidate who already thinks in the domain Salesforce is building toward, not one who needs to be onboarded to it.

## Key Features

1. **Distributed Trace Ingestion with Parent-Child Span Modeling** — A REST API accepting OpenTelemetry-compatible trace payloads, persisted to PostgreSQL with recursive CTE queries for hierarchical span traversal. Supports batch ingestion and idempotent writes using trace/span ID deduplication.

2. **Statistical Anomaly Detection Engine** — A background worker runs sliding-window Z-score analysis and exponentially weighted moving averages over agent latency and error-rate time series. Anomalies are scored, deduplicated, and surfaced via a queryable API with configurable sensitivity thresholds.

3. **Automated Test Case Generation from Interaction Logs** — A pipeline that parses stored agent interaction traces to extract input/output pairs, clusters semantically similar interactions using cosine similarity on token embeddings, and emits parameterized pytest test suites as code artifacts that can be committed to a repo.

4. **Aggregated Metrics API (p50/p95/p99 + Throughput)** — A high-performance read API backed by precomputed materialized views in PostgreSQL. Returns latency percentiles, error rates, and request throughput over configurable time windows (1m, 5m, 1h, 24h) with Redis caching for sub-10ms hot-path reads.

5. **SLA Rule Engine with Alerting** — A declarative YAML-defined rule system that evaluates agent performance against user-defined SLA thresholds on each metrics rollup cycle. Violations are persisted to a structured log and exposed via a webhook dispatch system with retry and deduplication guarantees.

---

## Keyword Coverage Report

### Tier 1 — Core Architecture

| Keyword | Justification |
|---------|--------------|
| Python | Primary implementation language for all services, workers, and test generation pipeline |
| SQL / PostgreSQL | Core storage layer: traces, spans, anomalies, SLA violations; uses CTEs, materialized views, window functions |
| Object-Oriented Design | Service layer uses OOP patterns: TraceIngestionService, AnomalyDetector, MetricsAggregator as distinct encapsulated classes |
| REST API / JSON | Primary interface for trace ingestion, metrics queries, and SLA rule management |
| LLM / AI Agent tooling | The domain being observed IS agentic AI; test generation uses embeddings from a local or hosted LLM API |

### Tier 2 — Surface Integration

| Keyword | Files |
|---------|-------|
| Docker | `Dockerfile`, `docker-compose.yml` (app + postgres + redis) |
| Redis | `cache.py` — TTL-based caching layer for metrics API hot paths |
| GitHub Actions CI | `.github/workflows/test.yml` — runs pytest suite on PR |
| Prometheus | `/metrics` endpoint emitting Prometheus-format counters and histograms |
| pytest / Test Automation | `tests/` directory with unit and integration tests for all service classes |

### Tier 3 — Documentation Only (Architecture Decision Records)

| Topic | ADR Summary |
|-------|-------------|
| Kafka vs Redis Streams | Evaluated Kafka for trace ingestion buffering; chose Redis Streams to avoid operational overhead at this scale. ADR documents migration path if throughput exceeds 10k spans/sec. |
| GraphQL vs REST | Considered GraphQL for flexible metrics queries; chose REST with query parameters for simplicity and HTTP cacheability. |
| AWS / Cloud Deployment | ADR documents how the service would be deployed on AWS ECS with RDS (PostgreSQL) and ElastiCache (Redis); not implemented locally but architecture is documented. |
| Java vs Python | Evaluated Java (Spring Boot) for stronger typed concurrency primitives; chose Python for faster iteration and richer ML/embedding ecosystem. ADR notes Java would be preferred at Salesforce production scale. |

### Not Covered

| Keyword | Reason |
|---------|--------|
| JavaScript / HTML | This is a backend/systems role; no frontend needed. Adding a UI would dilute focus without increasing relevance. |
| C++ | Not applicable to a Python cloud service; would require a fundamentally different project scope. |
| Java | Documented in ADR as the production alternative; not implemented to avoid language split that fragments the codebase. |
