# Task 5: Aggregated Metrics API

## System Overview

This task implements the high-performance metrics read path. It provides `GET /api/metrics` returning precomputed p50/p95/p99 latencies, error rates, and throughput for a given service and time window. The service reads from PostgreSQL materialized views (populated from span data) and uses the Redis cache layer for sub-10ms response times on hot-path queries. Cache keys incorporate service name and window size for granular invalidation.

## Files to Implement

### `app/api/metrics.py`
- **Responsibilities:** Flask blueprint defining the metrics query endpoint. Parses query parameters, delegates to `MetricsAggregator`, returns JSON response.
- **Public Interface:**
  ```python
  from flask import Blueprint

  metrics_bp = Blueprint("metrics", __name__, url_prefix="/api/metrics")

  @metrics_bp.route("", methods=["GET"])
  def get_metrics() -> tuple[dict, int]:
      """
      GET /api/metrics?service=<name>&window=<size>

      Query Parameters:
          service (str, required): Service name to query metrics for
          window (str, optional): Time window - one of "1m", "5m", "1h", "24h". Default "1h"

      Response 200:
      {
          "service": "agent_service",
          "window": "1h",
          "metrics": {
              "p50_latency_ms": 120.5,
              "p95_latency_ms": 450.2,
              "p99_latency_ms": 890.1,
              "error_rate": 0.023,
              "throughput": 15234
          },
          "cached": true,
          "timestamp": "2025-01-01T00:00:00Z"
      }

      Response 400: {"error": "service parameter is required"}
      Response 404: {"error": "No metrics found for service"}
      """
      ...

  @metrics_bp.route("/refresh", methods=["POST"])
  def refresh_materialized_views() -> tuple[dict, int]:
      """
      POST /api/metrics/refresh

      Triggers refresh of all materialized views.

      Response 200: {"status": "refreshed", "views": [...]}
      """
      ...
  ```
- **Dependencies:**
  - `app.services.metrics_aggregator.MetricsAggregator` (this task)
  - `app.cache.cache` (Task 3)

### `app/services/metrics_aggregator.py`
- **Responsibilities:** Core metrics query logic. Reads from materialized views, integrates with Redis cache, supports manual view refresh.
- **Public Interface:**
  ```python
  from typing import Optional
  from sqlalchemy.orm import Session

  class MetricsAggregator:
      VALID_WINDOWS: list[str] = ["1m", "5m", "1h", "24h"]
      CACHE_TTL: dict[str, int] = {
          "1m": 30,    # 30s TTL for 1-minute window
          "5m": 60,    # 60s TTL for 5-minute window
          "1h": 300,   # 5min TTL for 1-hour window
          "24h": 900,  # 15min TTL for 24-hour window
      }

      def __init__(self, session: Session, cache: "CacheLayer") -> None:
          """Initialize with database session and cache layer."""
          ...

      def get_metrics(self, service_name: str, window: str = "1h") -> Optional[dict]:
          """
          Retrieve aggregated metrics for a service and time window.

          Checks Redis cache first, falls back to materialized view query.
          Caches result with window-appropriate TTL.

          Args:
              service_name: Name of the service
              window: Time window ("1m", "5m", "1h", "24h")

          Returns:
              Dict with p50/p95/p99 latencies, error_rate, throughput.
              None if no data found for service.

          Raises:
              ValueError: If window is not in VALID_WINDOWS
          """
          ...

      def refresh_views(self) -> list[str]:
          """
          Refresh all materialized views.
          Executes REFRESH MATERIALIZED VIEW CONCURRENTLY for each view.

          Returns:
              List of refreshed view names
          """
          ...

      def _cache_key(self, service_name: str, window: str) -> str:
          """Generate cache key: 'metrics:{service_name}:{window}'"""
          ...

      def _query_materialized_view(self, service_name: str, window: str) -> Optional[dict]:
          """
          Query the appropriate materialized view for metrics.
          Maps window to view name: '1h' -> 'mv_metrics_1h'.
          Returns latest metrics row as dict.
          """
          ...
  ```
- **Dependencies:**
  - `app.models.metric.MetricRollup` (Task 2)
  - `app.cache.CacheLayer` (Task 3)
  - `sqlalchemy.orm.Session`

## Dependency Contracts (Read-Only)

### From Task 2: `app/models/metric.py`
```python
class MetricRollup(Base):
    __tablename__ = "metric_rollups"
    id: Mapped[int]
    service_name: Mapped[str]
    window_size: Mapped[str]        # "1m", "5m", "1h", "24h"
    window_start: Mapped[datetime]
    window_end: Mapped[datetime]
    p50_latency_ms: Mapped[float]
    p95_latency_ms: Mapped[float]
    p99_latency_ms: Mapped[float]
    error_rate: Mapped[float]
    throughput: Mapped[int]
    created_at: Mapped[datetime]
```

### From Task 3: `app/cache.py`
```python
class CacheLayer:
    def get(self, key: str) -> Optional[dict]: ...
    def set(self, key: str, value: dict, ttl_seconds: int = 60) -> None: ...
    def invalidate(self, key: str) -> None: ...
    def invalidate_pattern(self, pattern: str) -> None: ...
```

### From Task 3: `app/__init__.py`
```python
db: SQLAlchemy

def create_app(config_class=None) -> Flask: ...
```

### From Task 3: Blueprint Registration
The `metrics_bp` blueprint is registered by `create_app()` in `app/__init__.py`.
