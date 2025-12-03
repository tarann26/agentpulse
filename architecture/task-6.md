# Task 6: Statistical Anomaly Detection Service & Worker

## System Overview

This task implements the anomaly detection subsystem. A background worker periodically analyzes latency and error-rate time series from stored spans, applying sliding-window Z-score analysis and exponentially weighted moving averages (EWMA) to detect anomalies. Detected anomalies are scored, deduplicated against recent alerts, and persisted. A REST endpoint (`GET /api/anomalies`) exposes detected anomalies with configurable sensitivity threshold filtering.

## Files to Implement

### `app/api/anomalies.py`
- **Responsibilities:** Flask blueprint defining the anomaly query endpoint. Supports filtering by service, anomaly type, and sensitivity threshold.
- **Public Interface:**
  ```python
  from flask import Blueprint

  anomalies_bp = Blueprint("anomalies", __name__, url_prefix="/api/anomalies")

  @anomalies_bp.route("", methods=["GET"])
  def get_anomalies() -> tuple[dict, int]:
      """
      GET /api/anomalies?service=<name>&type=<type>&min_score=<float>&limit=<int>

      Query Parameters:
          service (str, optional): Filter by service name
          type (str, optional): Filter by anomaly type ("zscore", "ewma")
          min_score (float, optional): Minimum anomaly score threshold. Default 2.0
          limit (int, optional): Max results to return. Default 50

      Response 200:
      {
          "anomalies": [
              {
                  "id": 1,
                  "service_name": "agent_service",
                  "metric_name": "latency_p99",
                  "anomaly_type": "zscore",
                  "score": 3.45,
                  "threshold": 2.0,
                  "observed_value": 950.0,
                  "expected_value": 450.0,
                  "window_start": "2025-01-01T00:00:00Z",
                  "window_end": "2025-01-01T01:00:00Z",
                  "detected_at": "2025-01-01T01:00:05Z"
              }
          ],
          "total": 15,
          "limit": 50
      }
      """
      ...
  ```
- **Dependencies:**
  - `app.services.anomaly_detector.AnomalyDetector` (this task)
  - `app.db` session (Task 3)

### `app/services/anomaly_detector.py`
- **Responsibilities:** Core anomaly detection logic. Queries span time series, computes Z-scores and EWMA, identifies anomalies above threshold, deduplicates against recent detections.
- **Public Interface:**
  ```python
  from typing import Optional
  from sqlalchemy.orm import Session

  class AnomalyDetector:
      DEFAULT_WINDOW_SIZE: int = 60      # minutes
      DEFAULT_ZSCORE_THRESHOLD: float = 2.0
      DEFAULT_EWMA_ALPHA: float = 0.3

      def __init__(self, session: Session) -> None:
          """Initialize with a SQLAlchemy session."""
          ...

      def detect_anomalies(
          self,
          service_name: Optional[str] = None,
          window_minutes: int = 60,
          zscore_threshold: float = 2.0,
          ewma_alpha: float = 0.3,
      ) -> list[dict]:
          """
          Run anomaly detection across services.

          Analyzes latency (p50, p95, p99) and error_rate time series.
          Returns list of newly detected anomalies (already persisted).

          Args:
              service_name: Specific service to analyze, or None for all
              window_minutes: Sliding window size for analysis
              zscore_threshold: Z-score threshold for anomaly classification
              ewma_alpha: EWMA smoothing factor (0-1)

          Returns:
              List of anomaly dicts with score, type, values
          """
          ...

      def get_anomalies(
          self,
          service_name: Optional[str] = None,
          anomaly_type: Optional[str] = None,
          min_score: float = 2.0,
          limit: int = 50,
      ) -> tuple[list[dict], int]:
          """
          Query persisted anomalies with filters.

          Returns:
              (list of anomaly dicts, total count)
          """
          ...

      def _compute_zscore(self, values: list[float], current: float) -> float:
          """
          Compute Z-score for current value against historical values.
          Returns 0.0 if stddev is 0.
          """
          ...

      def _compute_ewma(self, values: list[float], alpha: float) -> float:
          """
          Compute Exponentially Weighted Moving Average.
          Returns the EWMA value for the series.
          """
          ...

      def _deduplicate(self, anomaly: dict, lookback_minutes: int = 30) -> bool:
          """
          Check if a similar anomaly was already detected recently.
          Returns True if this is a duplicate (should be skipped).
          Deduplicates on (service_name, metric_name, anomaly_type) within lookback window.
          """
          ...

      def _get_time_series(
          self, service_name: str, metric_name: str, window_minutes: int
      ) -> list[float]:
          """
          Extract time series values from spans table for a metric.
          Aggregates spans into per-minute buckets.
          """
          ...
  ```
- **Dependencies:**
  - `app.models.anomaly.Anomaly` (Task 2)
  - `app.models.trace.Span` (Task 2) — for querying time series
  - `sqlalchemy.orm.Session`

### `app/workers/anomaly_worker.py`
- **Responsibilities:** Background worker that runs anomaly detection on a configurable polling interval. Designed to be run as a standalone process.
- **Public Interface:**
  ```python
  def run_anomaly_worker(poll_interval: int = 60) -> None:
      """
      Start the anomaly detection background worker.

      Runs in an infinite loop:
      1. Create a new DB session
      2. Call AnomalyDetector.detect_anomalies()
      3. Log results
      4. Sleep for poll_interval seconds

      Args:
          poll_interval: Seconds between detection runs
      """
      ...

  if __name__ == "__main__":
      # Entry point: python -m app.workers.anomaly_worker
      run_anomaly_worker()
  ```
- **Dependencies:**
  - `app.services.anomaly_detector.AnomalyDetector` (this task)
  - `app.config.Config.ANOMALY_POLL_INTERVAL` (Task 2)
  - `app.create_app` (Task 3) — for app context

## Dependency Contracts (Read-Only)

### From Task 2: `app/models/anomaly.py`
```python
class Anomaly(Base):
    __tablename__ = "anomalies"
    id: Mapped[int]
    service_name: Mapped[str]
    metric_name: Mapped[str]
    anomaly_type: Mapped[str]       # "zscore", "ewma"
    score: Mapped[float]
    threshold: Mapped[float]
    observed_value: Mapped[float]
    expected_value: Mapped[float]
    window_start: Mapped[datetime]
    window_end: Mapped[datetime]
    detected_at: Mapped[datetime]
    is_deduplicated: Mapped[bool]
```

### From Task 2: `app/models/trace.py`
```python
class Span(Base):
    __tablename__ = "spans"
    id: Mapped[str]
    trace_id: Mapped[str]
    service_name: Mapped[str]
    start_time: Mapped[datetime]
    end_time: Mapped[datetime]
    duration_ms: Mapped[float]
    status: Mapped[str]
```

### From Task 2: `app/config.py`
```python
class Config:
    ANOMALY_POLL_INTERVAL: int  # seconds, default 60
```

### From Task 3: `app/__init__.py`
```python
db: SQLAlchemy
def create_app(config_class=None) -> Flask: ...
```

### From Task 3: Blueprint Registration
The `anomalies_bp` blueprint is registered by `create_app()` in `app/__init__.py`.
