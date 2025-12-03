# Task 9: Prometheus Metrics Export & CI/CD

## System Overview

This task instruments the Flask application with Prometheus metrics collection — counters, histograms, and gauges tracking request latency, trace ingestion throughput, anomaly detection counts, and SLA violations. It exposes a `/metrics` endpoint in Prometheus exposition format. It also creates the Prometheus scrape configuration and GitHub Actions CI workflow for automated testing.

## Files to Implement

### `app/metrics.py` (new file)
- **Responsibilities:** Define and register all Prometheus metrics. Provide middleware/decorators for automatic request instrumentation.
- **Public Interface:**
  ```python
  from prometheus_client import Counter, Histogram, Gauge

  # Request metrics
  REQUEST_COUNT = Counter(
      "agentpulse_http_requests_total",
      "Total HTTP requests",
      ["method", "endpoint", "status_code"]
  )
  REQUEST_LATENCY = Histogram(
      "agentpulse_http_request_duration_seconds",
      "HTTP request latency in seconds",
      ["method", "endpoint"]
  )

  # Trace ingestion metrics
  TRACES_INGESTED = Counter(
      "agentpulse_traces_ingested_total",
      "Total traces ingested"
  )
  SPANS_INGESTED = Counter(
      "agentpulse_spans_ingested_total",
      "Total spans ingested"
  )
  SPANS_DEDUPLICATED = Counter(
      "agentpulse_spans_deduplicated_total",
      "Total spans deduplicated"
  )

  # Anomaly metrics
  ANOMALIES_DETECTED = Counter(
      "agentpulse_anomalies_detected_total",
      "Total anomalies detected",
      ["service_name", "anomaly_type"]
  )

  # SLA metrics
  SLA_VIOLATIONS = Counter(
      "agentpulse_sla_violations_total",
      "Total SLA violations",
      ["service_name", "rule_name"]
  )
  SLA_WEBHOOKS_DISPATCHED = Counter(
      "agentpulse_sla_webhooks_dispatched_total",
      "Total SLA webhooks dispatched",
      ["status"]
  )

  def setup_prometheus(app: Flask) -> None:
      """
      Register Prometheus middleware with the Flask app.
      - Adds before_request/after_request hooks for request metrics
      - Registers /metrics endpoint using prometheus_client WSGI app
      """
      ...
  ```
- **Dependencies:**
  - `prometheus_client` library
  - `flask.Flask`

### `prometheus.yml`
- **Responsibilities:** Prometheus scrape configuration for the AgentPulse application.
- **Public Interface:**
  ```yaml
  global:
    scrape_interval: 15s
    evaluation_interval: 15s

  scrape_configs:
    - job_name: "agentpulse"
      static_configs:
        - targets: ["app:5000"]
      metrics_path: "/metrics"
      scrape_interval: 10s
  ```
- **Dependencies:** None

### `.github/workflows/test.yml`
- **Responsibilities:** GitHub Actions CI pipeline that runs pytest on push/PR to main branch.
- **Public Interface:**
  ```yaml
  name: Tests
  on:
    push:
      branches: [main]
    pull_request:
      branches: [main]

  jobs:
    test:
      runs-on: ubuntu-latest
      steps:
        - uses: actions/checkout@v4
        - uses: actions/setup-python@v5
          with:
            python-version: "3.11"
        - run: pip install -r requirements.txt
        - run: pytest tests/ -v --tb=short
  ```
- **Dependencies:** None
- **Cross-Platform Notes:** Uses `ubuntu-latest` runner which is standard and cross-platform compatible. No OS-specific commands.

### Updates to `app/main.py`
- **Responsibilities:** Import and call `setup_prometheus(app)` after app creation.
- **Public Interface:**
  ```python
  # Added line in app/main.py:
  from app.metrics import setup_prometheus
  setup_prometheus(app)
  ```
- **Dependencies:** `app.metrics.setup_prometheus` (this task)

## Dependency Contracts (Read-Only)

### From Task 3: `app/__init__.py`
```python
def create_app(config_class=None) -> Flask: ...
```

### From Task 3: `app/main.py`
```python
from app import create_app
app = create_app()
```
This task adds Prometheus instrumentation to the app created here.

**Note on cross-task metric instrumentation:** The Prometheus counters defined in `app/metrics.py` (e.g., `TRACES_INGESTED`, `ANOMALIES_DETECTED`, `SLA_VIOLATIONS`) are designed to be imported and incremented by Tasks 4, 6, and 7 respectively. However, this task only defines and registers the metrics — the actual increment calls in those services are the responsibility of their respective tasks. If those tasks choose not to increment Prometheus counters, the metrics will simply report 0.
