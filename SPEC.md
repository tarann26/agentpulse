# AgentPulse — Technical Specification

## Tech Stack

**Language & Frameworks:**
- Python 3.11+
- Flask (REST API framework)
- SQLAlchemy (ORM)
- pytest (testing framework)

**Data & Infrastructure:**
- PostgreSQL (trace storage, metrics persistence, materialized views)
- Redis (metrics caching, session state)
- Prometheus (metrics export)

**AI & Embeddings:**
- LLM API client (OpenAI, Anthropic, or local LLM) for test generation embeddings
- cosine-similarity (scikit-learn) for interaction clustering

## Features

1. **Distributed Trace Ingestion**
   - REST API accepting OpenTelemetry-compatible trace payloads
   - Parent-child span modeling with recursive CTE queries
   - Batch ingestion with idempotent writes via trace/span ID deduplication
   - Endpoint: `POST /api/traces`

2. **Statistical Anomaly Detection**
   - Background worker analyzing latency and error-rate time series
   - Sliding-window Z-score analysis and exponentially weighted moving averages
   - Anomaly scoring and deduplication
   - Queryable API with configurable sensitivity thresholds
   - Endpoint: `GET /api/anomalies`

3. **Automated Test Case Generation**
   - Pipeline parsing stored agent interaction traces
   - Semantic clustering of interactions using token embeddings
   - Emits parameterized pytest test suites as code artifacts
   - Endpoint: `POST /api/testgen/generate`

4. **Aggregated Metrics API**
   - High-performance read API with PostgreSQL materialized views
   - Returns: p50, p95, p99 latencies, error rates, throughput
   - Time windows: 1m, 5m, 1h, 24h
   - Redis caching for sub-10ms hot-path reads
   - Endpoint: `GET /api/metrics`

5. **SLA Rule Engine & Alerting**
   - Declarative YAML-defined rule system
   - Evaluates agent performance against SLA thresholds
   - Webhook dispatch with retry and deduplication
   - Endpoint: `POST /api/slas`, `GET /api/slas/violations`

## File Structure

```
agentpulse/
├── app/
│   ├── __init__.py
│   ├── main.py                 # Flask app entry point
│   ├── api/
│   │   ├── traces.py           # Trace ingestion endpoints
│   │   ├── metrics.py          # Metrics query endpoints
│   │   ├── anomalies.py        # Anomaly detection endpoints
│   │   ├── testgen.py          # Test generation endpoints
│   │   └── slas.py             # SLA management endpoints
│   ├── services/
│   │   ├── trace_ingestion.py  # TraceIngestionService
│   │   ├── anomaly_detector.py # AnomalyDetector
│   │   ├── metrics_aggregator.py # MetricsAggregator
│   │   ├── testgen_pipeline.py # Test generation pipeline
│   │   └── sla_engine.py       # SLA rule engine
│   ├── models/
│   │   ├── trace.py            # Trace/Span SQLAlchemy models
│   │   ├── metric.py           # Metric/aggregation models
│   │   ├── anomaly.py          # Anomaly models
│   │   └── sla.py              # SLA rule and violation models
│   ├── cache.py                # Redis caching layer
│   ├── config.py               # Environment-based config
│   └── workers/
│       ├── anomaly_worker.py   # Background anomaly detection job
│       └── sla_worker.py       # Background SLA evaluation job
├── tests/
│   ├── conftest.py             # pytest fixtures
│   ├── test_trace_ingestion.py
│   ├── test_anomaly_detection.py
│   ├── test_metrics_api.py
│   ├── test_testgen.py
│   └── test_sla_engine.py
├── migrations/
│   └── *.sql                   # PostgreSQL schema and views
├── docs/
│   ├── decisions/
│   │   ├── 0001-redis-vs-kafka.md
│   │   ├── 0002-rest-vs-graphql.md
│   │   ├── 0003-aws-deployment.md
│   │   └── 0004-python-vs-java.md
│   └── README.md               # API documentation
├── Dockerfile
├── docker-compose.yml
├── .github/
│   └── workflows/
│       └── test.yml            # CI/CD pipeline
├── requirements.txt
├── prometheus.yml
├── README.md
└── SPEC.md
```

## Dependencies

```
Flask==3.0.0
SQLAlchemy==2.0.20
psycopg2-binary==2.9.9
redis==5.0.1
pytest==7.4.3
prometheus-client==0.18.0
scikit-learn==1.3.2
requests==2.31.0
pyyaml==6.0.1
python-dotenv==1.0.0
```

## Database Schema (Key Tables)

- `spans` — Trace spans with parent_span_id for hierarchy
- `traces` — Root trace metadata
- `metrics_rollup_*` — Time-series metrics (materialized views)
- `anomalies` — Detected anomalies with scores
- `sla_rules` — YAML-parsed SLA definitions
- `sla_violations` — SLA breach records

Materialized views compute p50/p95/p99 latencies and error rates at 1m, 5m, 1h, 24h granularity.

## How to Run

### Prerequisites
- Python 3.11+, Docker & Docker Compose

### Setup & Run

```bash
# Clone and install dependencies
git clone <repo>
cd agentpulse
pip install -r requirements.txt

# Start infrastructure (PostgreSQL, Redis)
docker-compose up -d

# Run migrations
psql postgresql://user:password@localhost/agentpulse < migrations/schema.sql

# Start Flask app
export FLASK_APP=app/main.py
export FLASK_ENV=development
python -m flask run

# Background workers (separate terminal)
python -m app.workers.anomaly_worker
python -m app.workers.sla_worker

# Run tests
pytest tests/ -v
```

### API Examples

**Ingest trace:**
```bash
curl -X POST http://localhost:5000/api/traces \
  -H "Content-Type: application/json" \
  -d '{"traceId": "...", "spans": [...]}'
```

**Query metrics:**
```bash
curl http://localhost:5000/api/metrics?service=agent_service&window=1h
```

**Get anomalies:**
```bash
curl http://localhost:5000/api/anomalies?limit=10
```

**Generate tests:**
```bash
curl -X POST http://localhost:5000/api/testgen/generate \
  -H "Content-Type: application/json" \
  -d '{"traceIds": ["...", "..."]}'
```

## Monitoring

- **Prometheus metrics** available at `http://localhost:5000/metrics`
- **SLA violations** logged to database and dispatched via webhooks
- **Anomaly alerts** queryable via API

## Notes

- Trace deduplication ensures idempotent ingestion
- Redis caching on metrics API ensures sub-10ms response times for hot queries
- Materialized views update on a scheduled basis (configurable interval)
- Test generation clusters semantically similar interactions to avoid redundant test cases
- ADRs in `docs/decisions/` document considered-but-rejected alternatives (Kafka, GraphQL, AWS deployment, Java)
