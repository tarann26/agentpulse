# AgentPulse — Implementation Plan

## Task 1: Project Setup & Environment
**Depends on:** None
**Description:** Create virtual environment, install all dependencies from requirements.txt, initialize the project directory structure, and set up Docker Compose with PostgreSQL and Redis services.
**Deliverables:**
- `requirements.txt`
- `docker-compose.yml`
- `Dockerfile`
- `.env.example`
- `agentpulse/` directory scaffold (empty `__init__.py` files)

---

## Task 2: Configuration, Database Models & Migrations
**Depends on:** Task 1
**Description:** Implement environment-based configuration, define all SQLAlchemy ORM models (Trace, Span, Metric, Anomaly, SLARule, SLAViolation), and write PostgreSQL migration SQL including schema, indexes, and materialized views for p50/p95/p99 metrics at 1m/5m/1h/24h granularity.
**Deliverables:**
- `app/config.py`
- `app/models/trace.py`
- `app/models/metric.py`
- `app/models/anomaly.py`
- `app/models/sla.py`
- `migrations/schema.sql`

---

## Task 3: Flask App Entry Point & Redis Cache Layer
**Depends on:** Task 2
**Description:** Bootstrap the Flask application with blueprint registration, database initialization, and error handlers. Implement Redis caching layer with get/set/invalidate helpers used by the metrics hot path.
**Deliverables:**
- `app/__init__.py`
- `app/main.py`
- `app/cache.py`

---

## Task 4: Trace Ingestion API
**Depends on:** Task 3
**Description:** Implement `POST /api/traces` endpoint with OpenTelemetry-compatible payload parsing, idempotent span writes (deduplication by trace/span ID), and parent-child span hierarchy via recursive CTE queries. Include batch ingestion support.
**Deliverables:**
- `app/api/traces.py`
- `app/services/trace_ingestion.py`

---

## Task 5: Aggregated Metrics API
**Depends on:** Task 4
**Description:** Implement `GET /api/metrics` endpoint reading from PostgreSQL materialized views (p50/p95/p99 latencies, error rates, throughput). Add Redis caching layer for sub-10ms hot-path reads with configurable TTL per time window (1m, 5m, 1h, 24h).
**Deliverables:**
- `app/api/metrics.py`
- `app/services/metrics_aggregator.py`

---

## Task 6: Statistical Anomaly Detection Service & Worker
**Depends on:** Task 4
**Description:** Implement the anomaly detection service using sliding-window Z-score analysis and exponentially weighted moving averages over latency/error-rate time series. Add background worker polling at a configurable interval. Expose `GET /api/anomalies` with sensitivity threshold filtering.
**Deliverables:**
- `app/api/anomalies.py`
- `app/services/anomaly_detector.py`
- `app/workers/anomaly_worker.py`

---

## Task 7: SLA Rule Engine & Alerting
**Depends on:** Task 4
**Description:** Implement declarative YAML-based SLA rule parsing, evaluation engine comparing agent metrics against thresholds, violation recording with deduplication, and webhook dispatch with retry logic. Add background worker and expose `POST /api/slas` and `GET /api/slas/violations`.
**Deliverables:**
- `app/api/slas.py`
- `app/services/sla_engine.py`
- `app/workers/sla_worker.py`

---

## Task 8: Automated Test Case Generation Pipeline
**Depends on:** Task 4
**Description:** Implement the test generation pipeline: load stored interaction traces, compute token embeddings via LLM API client, cluster semantically similar interactions using cosine similarity (scikit-learn), and emit parameterized pytest test suites as Python code artifacts. Expose `POST /api/testgen/generate`.
**Deliverables:**
- `app/api/testgen.py`
- `app/services/testgen_pipeline.py`

---

## Task 9: Prometheus Metrics Export & CI/CD
**Depends on:** Task 3
**Description:** Instrument the Flask app with prometheus-client counters/histograms for request latency, trace ingestion rate, anomaly counts, and SLA violation counts. Expose `/metrics` endpoint. Add GitHub Actions workflow for automated testing and `prometheus.yml` scrape config.
**Deliverables:**
- `prometheus.yml`
- `.github/workflows/test.yml`
- Updated `app/main.py` with Prometheus instrumentation

---

## Task 10: Tests & API Documentation
**Depends on:** Tasks 4–8
**Description:** Write pytest test suites for all five feature areas using fixtures with an in-memory SQLite database and mocked Redis/LLM clients. Write API reference documentation covering all endpoints, request/response schemas, and example curl commands.
**Deliverables:**
- `tests/conftest.py`
- `tests/test_trace_ingestion.py`
- `tests/test_anomaly_detection.py`
- `tests/test_metrics_api.py`
- `tests/test_testgen.py`
- `tests/test_sla_engine.py`
- `docs/README.md`
