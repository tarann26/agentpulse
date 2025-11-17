# AgentPulse

**Observability and Automated Testing for LLM-Based Agent Workflows**

AgentPulse is a distributed observability platform that brings production-grade monitoring and automated testing to AI agent systems. It ingests OpenTelemetry-compatible execution traces, detects performance anomalies in real time, automatically generates regression test suites from historical interactions, and enforces SLA compliance with webhook-based alerting—giving engineering teams the operational visibility and quality assurance tools they need to run agentic AI at scale.

## Why AgentPulse?

As AI agents move into production, teams face a critical gap: traditional APM tools treat agents as black boxes, missing the semantic structure of multi-step agentic workflows. AgentPulse changes that by:

- **Trace agent execution hierarchies** — Capture the full call tree of agentic reasoning, tool invocations, and LLM calls with parent-child span relationships that mirror how agents actually think
- **Detect regressions before users notice** — Z-score and EWMA-based statistical anomaly detection spots latency spikes and error rate degradation in real time
- **Automate regression testing** — Mine historical interaction logs, cluster semantically similar agent behaviors, and emit parameterized pytest suites as code—reducing manual test maintenance
- **Enforce quality gates** — Define SLA rules in YAML, evaluate them against live metrics, dispatch violations to Slack/PagerDuty, and get visibility into when and why agent performance degrades

AgentPulse is built for the observability challenges of agentic workflows—where spans represent semantic units of agent reasoning, not just function calls—and where the cost of quality degradation (wrong decisions, repeated retries, hallucinated API calls) demands proactive detection and remediation.

## Features

### 1. Distributed Trace Ingestion
Ingest OpenTelemetry-compatible traces with parent-child span modeling, automatic deduplication, and PostgreSQL persistence. Supports batch ingestion for high-throughput scenarios.

```bash
curl -X POST http://localhost:5000/api/traces \
  -H "Content-Type: application/json" \
  -d '{
    "traceId": "abc123",
    "serviceName": "agent_service",
    "spans": [
      {
        "spanId": "span-1",
        "parentSpanId": null,
        "operationName": "agent_run",
        "serviceName": "agent_service",
        "startTime": "2025-01-01T00:00:00Z",
        "endTime": "2025-01-01T00:00:01Z",
        "status": "ok",
        "attributes": {"model": "gpt-4"}
      }
    ]
  }'
```

### 2. Statistical Anomaly Detection
Real-time anomaly detection using sliding-window Z-scores and exponentially weighted moving averages. Identifies latency regressions and error rate spikes with configurable sensitivity thresholds.

```bash
curl "http://localhost:5000/api/anomalies?service=agent_service&min_score=3.0&limit=20"
```

### 3. Automated Test Case Generation
Extract interaction patterns from stored traces, cluster semantically similar agent behaviors using token embeddings, and emit parameterized pytest test suites as production-ready code artifacts.

```bash
curl -X POST http://localhost:5000/api/testgen/generate \
  -H "Content-Type: application/json" \
  -d '{"traceIds": ["trace-1", "trace-2"], "clusterThreshold": 0.85}'
```

### 4. Aggregated Metrics API
High-performance reads on p50/p95/p99 latencies, error rates, and throughput across configurable time windows (1m, 5m, 1h, 24h). PostgreSQL materialized views and Redis caching deliver sub-10ms response times.

```bash
curl "http://localhost:5000/api/metrics?service=agent_service&window=1h"
```

### 5. SLA Rule Engine & Alerting
Declarative YAML-based SLA rules that evaluate agent performance against user-defined thresholds. Violations trigger webhooks (with retry) to Slack, PagerDuty, or custom systems.

```bash
curl -X POST http://localhost:5000/api/slas \
  -H "Content-Type: application/json" \
  -d '{
    "name": "agent_latency_sla",
    "service_name": "agent_service",
    "metric_name": "latency_p99",
    "operator": "lt",
    "threshold": 500.0,
    "window_size": "1h",
    "webhook_url": "https://hooks.slack.com/..."
  }'
```

## Tech Stack

| Component | Technology | Why |
|-----------|------------|-----|
| **Language** | Python 3.11+ | Rich data science ecosystem, fast iteration on ML features (embeddings, clustering), strong async/worker patterns |
| **REST API** | Flask | Lightweight, explicit routing, easy to test—perfect for a domain-specific analytics service |
| **Data Storage** | PostgreSQL | Relational schema for traces/spans/metrics; CTEs for hierarchical queries; materialized views for pre-aggregation |
| **Caching** | Redis | Sub-10ms cache hits on metrics; pub/sub for async worker signaling |
| **Metrics** | Prometheus | Industry standard for observability; native histogram/counter support |
| **AI/Embeddings** | scikit-learn (local TF-IDF) + OpenAI/Anthropic APIs | Token-based semantic clustering for test generation; fallback to TF-IDF if LLM unavailable |
| **Testing** | pytest | Comprehensive test coverage across unit, integration, and end-to-end scenarios |
| **Deployment** | Docker & Docker Compose | Reproducible local development; simple path to production on K8s or cloud functions |

## Getting Started

### Prerequisites

- Python 3.11+ (tested on 3.14)
- Docker & Docker Compose
- PostgreSQL 13+ (via Docker, or local install)
- Redis 6+ (via Docker, or local install)

### Installation

1. **Clone the repository:**
   ```bash
   git clone https://github.com/yourusername/agentpulse.git
   cd agentpulse
   ```

2. **Install Python dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Start infrastructure services:**
   ```bash
   docker-compose up -d
   ```

   This starts PostgreSQL (port 5432) and Redis (port 6379). Verify with:
   ```bash
   docker-compose ps
   ```

4. **Initialize the database:**
   ```bash
   psql postgresql://user:password@localhost:5432/agentpulse < migrations/schema.sql
   ```

5. **Start the Flask application:**
   ```bash
   export FLASK_APP=app/main.py
   export FLASK_ENV=development
   python3 -m flask run
   ```

   The API is now available at `http://localhost:5000`.

6. **(Optional) Start background workers:**

   In separate terminal windows, run:
   ```bash
   python3 -m app.workers.anomaly_worker
   python3 -m app.workers.sla_worker
   ```

7. **Run tests:**
   ```bash
   pytest tests/ -v
   ```

### Configuration

AgentPulse reads environment variables from a `.env` file:

```bash
cp .env.example .env
# Edit .env with your settings:
# - DATABASE_URL
# - REDIS_URL
# - OPENAI_API_KEY (for embeddings; optional, will fallback to TF-IDF)
# - PROMETHEUS_PUSHGATEWAY_URL (optional)
```

## Usage Examples

### Example 1: Ingest a Trace

```bash
curl -X POST http://localhost:5000/api/traces \
  -H "Content-Type: application/json" \
  -d '{
    "traceId": "agent-run-001",
    "serviceName": "ai_agent",
    "spans": [
      {
        "spanId": "span-001",
        "parentSpanId": null,
        "operationName": "agent_think",
        "serviceName": "ai_agent",
        "startTime": "2025-01-01T10:00:00Z",
        "endTime": "2025-01-01T10:00:02.5Z",
        "status": "ok",
        "attributes": {"model": "gpt-4", "temperature": 0.7}
      },
      {
        "spanId": "span-002",
        "parentSpanId": "span-001",
        "operationName": "tool_call",
        "serviceName": "ai_agent",
        "startTime": "2025-01-01T10:00:01Z",
        "endTime": "2025-01-01T10:00:02Z",
        "status": "ok",
        "attributes": {"tool": "web_search"}
      }
    ]
  }'
```

**Response (201 Created):**
```json
{
  "traceId": "agent-run-001",
  "spansIngested": 2,
  "spansDeduplicated": 0
}
```

### Example 2: Query Metrics

```bash
curl "http://localhost:5000/api/metrics?service=ai_agent&window=1h"
```

**Response (200 OK):**
```json
{
  "service": "ai_agent",
  "window": "1h",
  "metrics": {
    "p50_latency_ms": 1250.5,
    "p95_latency_ms": 3100.2,
    "p99_latency_ms": 4500.1,
    "error_rate": 0.012,
    "throughput": 342
  },
  "cached": false,
  "timestamp": "2025-01-01T11:00:00Z"
}
```

### Example 3: Check for Anomalies

```bash
curl "http://localhost:5000/api/anomalies?service=ai_agent&min_score=2.5&limit=10"
```

**Response (200 OK):**
```json
{
  "anomalies": [
    {
      "id": 15,
      "service_name": "ai_agent",
      "metric_name": "latency_p99",
      "anomaly_type": "zscore",
      "score": 3.2,
      "threshold": 2.5,
      "observed_value": 6200.0,
      "expected_value": 4500.0,
      "window_start": "2025-01-01T10:00:00Z",
      "window_end": "2025-01-01T11:00:00Z",
      "detected_at": "2025-01-01T11:00:05Z"
    }
  ],
  "total": 1,
  "limit": 10
}
```

### Example 4: Create an SLA Rule

```bash
curl -X POST http://localhost:5000/api/slas \
  -H "Content-Type: application/json" \
  -d '{
    "name": "ai_agent_p99_sla",
    "service_name": "ai_agent",
    "metric_name": "latency_p99",
    "operator": "lt",
    "threshold": 5000.0,
    "window_size": "1h",
    "webhook_url": "https://hooks.slack.com/services/YOUR/WEBHOOK/URL"
  }'
```

**Response (201 Created):**
```json
{
  "id": 1,
  "name": "ai_agent_p99_sla",
  "service_name": "ai_agent",
  "metric_name": "latency_p99",
  "operator": "lt",
  "threshold": 5000.0,
  "window_size": "1h",
  "is_active": true
}
```

### Example 5: Generate Tests from Traces

```bash
curl -X POST http://localhost:5000/api/testgen/generate \
  -H "Content-Type: application/json" \
  -d '{
    "traceIds": ["agent-run-001", "agent-run-002"],
    "clusterThreshold": 0.85,
    "outputFormat": "pytest"
  }'
```

**Response (200 OK):**
```json
{
  "testSuite": "import pytest\n\n@pytest.mark.parametrize(...)\ndef test_agent_interaction(...): ...",
  "stats": {
    "tracesProcessed": 2,
    "interactionsExtracted": 8,
    "clustersFormed": 2,
    "testCasesGenerated": 2
  }
}
```

## Project Structure

```
agentpulse/
├── app/
│   ├── __init__.py              # Flask app factory
│   ├── main.py                  # Entry point
│   ├── config.py                # Environment-based config
│   ├── cache.py                 # Redis caching layer
│   │
│   ├── api/
│   │   ├── traces.py            # Trace ingestion endpoints
│   │   ├── metrics.py           # Metrics API endpoints
│   │   ├── anomalies.py         # Anomaly detection endpoints
│   │   ├── testgen.py           # Test generation endpoints
│   │   └── slas.py              # SLA management endpoints
│   │
│   ├── services/
│   │   ├── trace_ingestion.py   # TraceIngestionService (span hierarchy, dedup)
│   │   ├── metrics_aggregator.py# MetricsAggregator (materialized views, caching)
│   │   ├── anomaly_detector.py  # AnomalyDetector (Z-score, EWMA)
│   │   ├── testgen_pipeline.py  # TestGenPipeline (extraction, clustering, codegen)
│   │   └── sla_engine.py        # SLAEngine (rule evaluation, webhook dispatch)
│   │
│   ├── models/
│   │   ├── trace.py             # Trace, Span SQLAlchemy models
│   │   ├── metric.py            # Metric, MetricsRollup models
│   │   ├── anomaly.py           # Anomaly model
│   │   └── sla.py               # SLARule, SLAViolation models
│   │
│   └── workers/
│       ├── anomaly_worker.py    # Background anomaly detection job
│       └── sla_worker.py        # Background SLA evaluation job
│
├── tests/
│   ├── conftest.py              # pytest fixtures (app, db, cache, mocks)
│   ├── test_trace_ingestion.py  # Trace API and service tests
│   ├── test_metrics_api.py      # Metrics API and aggregator tests
│   ├── test_anomaly_detection.py# Anomaly detection tests
│   ├── test_testgen.py          # Test generation pipeline tests
│   ├── test_sla_engine.py       # SLA rule engine tests
│   └── unit/
│       ├── test_task_5.py       # Metrics aggregator unit tests
│       ├── test_task_6.py       # (Additional unit tests)
│       ├── test_task_8.py       # (Additional unit tests)
│       └── test_task_10.py      # Integration and documentation tests
│
├── migrations/
│   └── schema.sql               # PostgreSQL schema, materialized views
│
├── docs/
│   ├── README.md                # API reference documentation
│   └── decisions/
│       ├── 0001-redis-vs-kafka.md
│       ├── 0002-rest-vs-graphql.md
│       ├── 0003-aws-deployment.md
│       └── 0004-python-vs-java.md
│
├── Dockerfile                   # Container image definition
├── docker-compose.yml           # Local dev environment (postgres, redis)
├── prometheus.yml               # Prometheus scrape configuration
├── requirements.txt             # Python dependencies
├── .env.example                 # Environment variable template
├── .gitignore                   # Git ignore rules
└── README.md                    # This file
```

## API Documentation

Full API reference is available in `docs/README.md`. Key endpoints:

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/traces` | POST | Ingest OpenTelemetry traces |
| `/api/traces/<trace_id>` | GET | Retrieve trace with span hierarchy |
| `/api/metrics` | GET | Query aggregated metrics (p50/p95/p99, error rate, throughput) |
| `/api/metrics/refresh` | POST | Manually refresh PostgreSQL materialized views |
| `/api/anomalies` | GET | Query detected anomalies with filters |
| `/api/testgen/generate` | POST | Generate pytest test suites from traces |
| `/api/slas` | POST/GET | Create and list SLA rules |
| `/api/slas/<rule_id>` | PUT/DELETE | Update or delete SLA rules |
| `/api/slas/violations` | GET | Query SLA violations |
| `/metrics` | GET | Prometheus metrics endpoint |

## Monitoring

### Prometheus Metrics

AgentPulse exposes Prometheus-compatible metrics at `/metrics`:

```bash
curl http://localhost:5000/metrics | grep agentpulse_
```

Key metrics:
- `agentpulse_traces_ingested_total` — Total traces ingested
- `agentpulse_spans_processed_total` — Total spans processed
- `agentpulse_anomalies_detected_total` — Total anomalies detected
- `agentpulse_request_duration_seconds` — HTTP request latency (histogram)

### Database Monitoring

Monitor PostgreSQL with:
```bash
psql postgresql://user:password@localhost:5432/agentpulse -c "SELECT COUNT(*) FROM spans;"
```

### Redis Monitoring

Monitor Redis cache hits/misses with:
```bash
redis-cli INFO stats
```

## Troubleshooting

### Dependency Version Conflicts

**Issue:** `pip install -r requirements.txt` fails with version conflicts.

**Solution:**
- Python 3.14 has stricter SQLAlchemy compatibility. If you're on Python 3.11/3.12, downgrade SQLAlchemy:
  ```bash
  pip install 'SQLAlchemy>=2.0.20,<2.1.0'
  ```
- For dependency tree visualization, use:
  ```bash
  pip install pipdeptree
  pipdeptree | grep -E "(SQLAlchemy|Flask|psycopg2)"
  ```

### Environment Variable Misconfigurations

**Issue:** `OperationalError: could not connect to server: Connection refused`

**Solution:**
- Verify PostgreSQL is running:
  ```bash
  docker-compose ps | grep postgres
  ```
- Check `DATABASE_URL` in `.env` matches docker-compose settings:
  ```bash
  cat .env | grep DATABASE_URL
  # Should be: postgresql://user:password@localhost:5432/agentpulse
  ```
- Verify credentials match docker-compose.yml:
  ```bash
  grep "POSTGRES_" docker-compose.yml
  ```

**Issue:** `ConnectionError: Error connecting to redis://localhost:6379`

**Solution:**
- Verify Redis is running:
  ```bash
  docker-compose ps | grep redis
  ```
- Test Redis connectivity:
  ```bash
  redis-cli ping  # Should output: PONG
  ```
- Check `REDIS_URL` in `.env`:
  ```bash
  echo $REDIS_URL
  # Should be: redis://localhost:6379
  ```

### Platform-Specific Issues

**macOS (Apple Silicon / M1 / M2):**
- Docker images may not support ARM64. Use:
  ```yaml
  # In docker-compose.yml, pin images:
  postgres:15:  # Use explicit version tags
  redis:7-alpine
  ```

**Linux (Ubuntu/Debian):**
- PostgreSQL socket location may differ. Use TCP connection in `DATABASE_URL`:
  ```bash
  export DATABASE_URL="postgresql://user:password@127.0.0.1:5432/agentpulse"
  ```

**Windows (with WSL2):**
- Path separators in migration scripts. Use forward slashes:
  ```bash
  psql -U user -d agentpulse -f migrations/schema.sql
  ```

### Database/Service Connection Problems

**Issue:** `FATAL: database "agentpulse" does not exist`

**Solution:**
- Create the database:
  ```bash
  docker-compose exec postgres psql -U user -c "CREATE DATABASE agentpulse;"
  ```
- Or drop and recreate:
  ```bash
  docker-compose down -v  # Remove volumes
  docker-compose up -d    # Restart
  psql postgresql://user:password@localhost:5432/postgres -c "CREATE DATABASE agentpulse;"
  ```

**Issue:** `psycopg2.OperationalError: SCRAM authentication failed`

**Solution:**
- Verify password is correct in `.env` and docker-compose.yml
- Restart PostgreSQL:
  ```bash
  docker-compose down postgres
  docker-compose up -d postgres
  sleep 5  # Wait for startup
  ```

**Issue:** `Redis timeout errors in tests`

**Solution:**
- Flush Redis cache between test runs:
  ```bash
  redis-cli FLUSHALL
  ```
- Or set `REDIS_URL=None` in `.env` to skip caching during tests:
  ```bash
  REDIS_URL=None pytest tests/
  ```

### Port Conflicts

**Issue:** `Address already in use` on port 5000 (Flask), 5432 (PostgreSQL), or 6379 (Redis)

**Solution for Flask:**
- Use a different port:
  ```bash
  export FLASK_PORT=5001
  python3 -m flask run --port 5001
  ```

**Solution for PostgreSQL:**
- Check what's using port 5432:
  ```bash
  lsof -i :5432
  ```
- Either kill the process or change docker-compose.yml:
  ```yaml
  postgres:
    ports:
      - "5433:5432"  # Map to 5433 instead
  ```
- Update `DATABASE_URL`:
  ```bash
  export DATABASE_URL="postgresql://user:password@localhost:5433/agentpulse"
  ```

**Solution for Redis:**
- Similar process:
  ```bash
  lsof -i :6379
  ```
- Change docker-compose.yml or `REDIS_URL`:
  ```bash
  export REDIS_URL="redis://localhost:6380"
  ```

### Common Error Messages

| Error | Cause | Fix |
|-------|-------|-----|
| `ModuleNotFoundError: No module named 'app'` | Python path issue | Run from repo root: `cd agentpulse` |
| `KeyError: 'FLASK_APP'` | Missing environment variable | `export FLASK_APP=app/main.py` |
| `pytest: command not found` | pytest not installed | `pip install pytest` |
| `ImportError: cannot import name 'create_app'` | Stale .pyc files | `find . -type d -name __pycache__ -exec rm -r {} +` 2>/dev/null \|  |
| `CRITICAL: Worker with pid X was terminated` | Worker crash during tests | Check logs: `docker-compose logs postgres` |
| `ERROR: could not find a version` | Pip index issue | `pip install --upgrade pip setuptools` |

### Resetting Your Development Environment

If everything is broken, start fresh:

```bash
# Stop and remove containers, volumes, images
docker-compose down -v

# Remove Python cache
find . -type d -name __pycache__ -exec rm -r {} + 2>/dev/null
find . -type f -name "*.pyc" -delete

# Remove installed packages
pip uninstall -y -r requirements.txt

# Reinstall and restart
pip install -r requirements.txt
docker-compose up -d
psql postgresql://user:password@localhost:5432/postgres -c "CREATE DATABASE agentpulse;"
psql postgresql://user:password@localhost:5432/agentpulse < migrations/schema.sql
```

## Testing

Run the full test suite:

```bash
pytest tests/ -v --tb=short
```

Run a specific test file:

```bash
pytest tests/test_trace_ingestion.py -v
```

Run tests matching a pattern:

```bash
pytest -k "test_anomaly" -v
```

Generate a coverage report:

```bash
pytest tests/ --cov=app --cov-report=html
open htmlcov/index.html
```

## Performance Notes

- **Trace ingestion:** ~10k spans/sec on a single Flask process (PostgreSQL I/O bound)
- **Metrics queries:** <10ms p99 latency with Redis caching (warm cache)
- **Anomaly detection:** Background worker processes 1-hour windows every 5 minutes
- **Test generation:** ~100ms per trace (depends on LLM API latency for embeddings)

For higher throughput, consider:
1. Horizontal scaling with load balancer
2. Kafka for trace buffering (see ADR-0001 in `docs/decisions/`)
3. Read replicas for PostgreSQL queries
4. CloudFront/CDN for metrics API responses

## Architecture Decisions

Design decisions and trade-offs are documented in `docs/decisions/`:

- **ADR-0001:** Redis vs Kafka for trace ingestion buffering
- **ADR-0002:** REST vs GraphQL for metrics queries
- **ADR-0003:** AWS deployment strategy (ECS, RDS, ElastiCache)
- **ADR-0004:** Python vs Java for the service runtime

## License

MIT — See LICENSE file for details.

## Contributing

Contributions welcome! Please:

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/my-feature`)
3. Write tests for new functionality
4. Submit a pull request

## Support

For issues, questions, or feedback:

1. Check the [troubleshooting section](#troubleshooting) above
2. Review existing issues on GitHub
3. Open a new issue with:
   - Python version (`python3 --version`)
   - Docker version (`docker --version`)
   - Steps to reproduce
   - Full error message and logs

---

**Built for teams shipping agentic AI.** AgentPulse brings production observability to AI agents—the same rigor that powers cloud infrastructure, now for your AI systems.
