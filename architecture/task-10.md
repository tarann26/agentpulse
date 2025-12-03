# Task 10: Tests & API Documentation

## System Overview

This task creates the comprehensive pytest test suite covering all five feature areas (trace ingestion, metrics API, anomaly detection, test generation, SLA engine) along with shared test fixtures. Tests use an in-memory SQLite database and mock Redis/LLM clients for isolation and speed. It also produces API reference documentation covering all endpoints.

## Files to Implement

### `tests/conftest.py`
- **Responsibilities:** Shared pytest fixtures providing a test Flask app, in-memory database, mocked Redis cache, and mocked LLM client.
- **Public Interface:**
  ```python
  import pytest
  from flask import Flask
  from unittest.mock import MagicMock

  @pytest.fixture
  def app() -> Flask:
      """
      Create test Flask app with:
      - TestConfig (SQLite in-memory DB)
      - All blueprints registered
      - Database tables created
      Yields the app, tears down DB after test.
      """
      ...

  @pytest.fixture
  def client(app: Flask):
      """Flask test client for making HTTP requests."""
      ...

  @pytest.fixture
  def db_session(app: Flask):
      """
      Scoped database session for direct model manipulation in tests.
      Rolls back after each test.
      """
      ...

  @pytest.fixture
  def mock_cache() -> MagicMock:
      """
      Mocked CacheLayer with:
      - get() returns None (cache miss)
      - set() is a no-op
      - invalidate() is a no-op
      Can be configured per-test for cache hit scenarios.
      """
      ...

  @pytest.fixture
  def mock_llm_client() -> MagicMock:
      """
      Mocked LLM API responses for embedding generation.
      Returns deterministic embedding vectors.
      """
      ...

  @pytest.fixture
  def sample_trace_payload() -> dict:
      """
      Standard OpenTelemetry-compatible trace payload for testing.
      Contains 1 trace with 3 spans (root + 2 children).
      """
      ...

  @pytest.fixture
  def sample_sla_rule() -> dict:
      """Standard SLA rule payload for testing."""
      ...
  ```
- **Dependencies:**
  - `app.create_app` (Task 3)
  - `app.config.TestConfig` (Task 2)
  - `app.models.trace.Base` (Task 2)

### `tests/test_trace_ingestion.py`
- **Responsibilities:** Test trace ingestion endpoint and service.
- **Public Interface:**
  ```python
  class TestTraceIngestionAPI:
      def test_ingest_valid_trace(self, client, sample_trace_payload): ...
      def test_ingest_duplicate_spans_are_deduplicated(self, client): ...
      def test_ingest_missing_trace_id_returns_400(self, client): ...
      def test_ingest_empty_spans_returns_400(self, client): ...
      def test_get_trace_by_id(self, client, sample_trace_payload): ...
      def test_get_trace_not_found_returns_404(self, client): ...
      def test_get_trace_spans_returns_flat_list(self, client, sample_trace_payload): ...
      def test_batch_ingest_multiple_spans(self, client): ...

  class TestTraceIngestionService:
      def test_span_hierarchy_built_correctly(self, db_session): ...
      def test_deduplication_by_span_id(self, db_session): ...
      def test_duration_ms_computed(self, db_session): ...
  ```
- **Dependencies:**
  - Fixtures from `conftest.py`
  - `app.services.trace_ingestion.TraceIngestionService` (Task 4)

### `tests/test_metrics_api.py`
- **Responsibilities:** Test metrics API endpoint and aggregator service.
- **Public Interface:**
  ```python
  class TestMetricsAPI:
      def test_get_metrics_valid_service(self, client, db_session): ...
      def test_get_metrics_missing_service_returns_400(self, client): ...
      def test_get_metrics_invalid_window_returns_400(self, client): ...
      def test_get_metrics_returns_cached_result(self, client, mock_cache): ...
      def test_get_metrics_no_data_returns_404(self, client): ...
      def test_refresh_materialized_views(self, client): ...

  class TestMetricsAggregator:
      def test_cache_key_format(self): ...
      def test_valid_windows(self): ...
      def test_ttl_per_window(self): ...
  ```
- **Dependencies:**
  - Fixtures from `conftest.py`
  - `app.services.metrics_aggregator.MetricsAggregator` (Task 5)

### `tests/test_anomaly_detection.py`
- **Responsibilities:** Test anomaly detection endpoint, service logic, and statistical computations.
- **Public Interface:**
  ```python
  class TestAnomalyAPI:
      def test_get_anomalies_default_params(self, client, db_session): ...
      def test_get_anomalies_filtered_by_service(self, client, db_session): ...
      def test_get_anomalies_filtered_by_min_score(self, client, db_session): ...
      def test_get_anomalies_with_limit(self, client, db_session): ...

  class TestAnomalyDetector:
      def test_zscore_computation(self): ...
      def test_ewma_computation(self): ...
      def test_zscore_zero_stddev_returns_zero(self): ...
      def test_anomaly_deduplication(self, db_session): ...
      def test_detect_anomalies_persists_results(self, db_session): ...
  ```
- **Dependencies:**
  - Fixtures from `conftest.py`
  - `app.services.anomaly_detector.AnomalyDetector` (Task 6)

### `tests/test_testgen.py`
- **Responsibilities:** Test the test generation pipeline endpoint and service.
- **Public Interface:**
  ```python
  class TestTestGenAPI:
      def test_generate_tests_valid_request(self, client, db_session, mock_llm_client): ...
      def test_generate_tests_empty_trace_ids_returns_400(self, client): ...
      def test_generate_tests_no_traces_found_returns_404(self, client): ...

  class TestTestGenPipeline:
      def test_extract_interactions_from_spans(self, db_session): ...
      def test_cluster_interactions_by_similarity(self, mock_llm_client): ...
      def test_generate_pytest_code_output_format(self): ...
      def test_fallback_to_tfidf_when_api_unavailable(self, db_session): ...
  ```
- **Dependencies:**
  - Fixtures from `conftest.py`
  - `app.services.testgen_pipeline.TestGenPipeline` (Task 8)

### `tests/test_sla_engine.py`
- **Responsibilities:** Test SLA rule CRUD, violation detection, and webhook dispatch.
- **Public Interface:**
  ```python
  class TestSLAAPI:
      def test_create_sla_rule(self, client, sample_sla_rule): ...
      def test_create_duplicate_rule_returns_409(self, client, sample_sla_rule): ...
      def test_list_sla_rules(self, client, db_session): ...
      def test_update_sla_rule(self, client, db_session): ...
      def test_delete_sla_rule(self, client, db_session): ...
      def test_get_violations(self, client, db_session): ...

  class TestSLAEngine:
      def test_threshold_check_lt(self): ...
      def test_threshold_check_gt(self): ...
      def test_threshold_check_lte(self): ...
      def test_threshold_check_gte(self): ...
      def test_evaluate_rules_creates_violation(self, db_session): ...
      def test_violation_deduplication(self, db_session): ...
      def test_webhook_dispatch_with_retry(self): ...
      def test_webhook_dispatch_failure_recorded(self): ...
  ```
- **Dependencies:**
  - Fixtures from `conftest.py`
  - `app.services.sla_engine.SLAEngine` (Task 7)

### `docs/README.md`
- **Responsibilities:** API reference documentation for all AgentPulse endpoints.
- **Public Interface:** Markdown document covering:
  - Overview and base URL
  - Authentication (none for v1)
  - Endpoints per feature:
    - `POST /api/traces` — request/response schema, examples
    - `GET /api/traces/<id>` — response schema
    - `GET /api/metrics` — query params, response schema
    - `POST /api/metrics/refresh` — response schema
    - `GET /api/anomalies` — query params, response schema
    - `POST /api/testgen/generate` — request/response schema
    - `POST /api/slas` — request/response schema
    - `GET /api/slas` — query params, response schema
    - `PUT /api/slas/<id>` — request schema
    - `DELETE /api/slas/<id>`
    - `GET /api/slas/violations` — query params, response schema
    - `GET /metrics` — Prometheus format
  - Error response format
  - Example curl commands
- **Dependencies:** All API endpoint contracts from Tasks 4-9

## Dependency Contracts (Read-Only)

### From Task 2: `app/config.py`
```python
class TestConfig(Config):
    TESTING: bool  # True
    SQLALCHEMY_DATABASE_URI: str  # "sqlite:///:memory:"
```

### From Task 2: `app/models/trace.py`
```python
class Base(DeclarativeBase): pass
class Trace(Base): ...
class Span(Base): ...
```

### From Task 3: `app/__init__.py`
```python
def create_app(config_class=None) -> Flask: ...
```

### From Task 3: `app/cache.py`
```python
class CacheLayer:
    def get(self, key: str) -> Optional[dict]: ...
    def set(self, key: str, value: dict, ttl_seconds: int) -> None: ...
```

### From Task 4: `app/services/trace_ingestion.py`
```python
class TraceIngestionService:
    def __init__(self, session: Session) -> None: ...
    def ingest_trace(self, payload: dict) -> dict: ...
    def get_trace(self, trace_id: str) -> Optional[dict]: ...
```

### From Task 5: `app/services/metrics_aggregator.py`
```python
class MetricsAggregator:
    def __init__(self, session: Session, cache: CacheLayer) -> None: ...
    def get_metrics(self, service_name: str, window: str) -> Optional[dict]: ...
```

### From Task 6: `app/services/anomaly_detector.py`
```python
class AnomalyDetector:
    def __init__(self, session: Session) -> None: ...
    def detect_anomalies(...) -> list[dict]: ...
    def get_anomalies(...) -> tuple[list[dict], int]: ...
```

### From Task 7: `app/services/sla_engine.py`
```python
class SLAEngine:
    def __init__(self, session: Session) -> None: ...
    def create_rule(self, rule_data: dict) -> dict: ...
    def evaluate_rules(self) -> list[dict]: ...
    def get_violations(...) -> tuple[list[dict], int]: ...
```

### From Task 8: `app/services/testgen_pipeline.py`
```python
class TestGenPipeline:
    def __init__(self, session: Session, llm_api_url: str, llm_api_key: str) -> None: ...
    def generate(self, trace_ids: list[str], ...) -> dict: ...
```
