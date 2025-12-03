# Task 7: SLA Rule Engine & Alerting

## System Overview

This task implements the SLA monitoring subsystem. Users define SLA rules declaratively (via API with YAML-compatible structure), specifying metric thresholds per service. A background worker evaluates rules against the latest metrics on each rollup cycle. Violations are persisted with deduplication, and webhooks are dispatched with retry logic. REST endpoints expose rule CRUD and violation queries.

## Files to Implement

### `app/api/slas.py`
- **Responsibilities:** Flask blueprint defining SLA rule management and violation query endpoints.
- **Public Interface:**
  ```python
  from flask import Blueprint

  slas_bp = Blueprint("slas", __name__, url_prefix="/api/slas")

  @slas_bp.route("", methods=["POST"])
  def create_sla_rule() -> tuple[dict, int]:
      """
      POST /api/slas

      Request body:
      {
          "name": "agent_latency_sla",
          "service_name": "agent_service",
          "metric_name": "latency_p99",
          "operator": "lt",
          "threshold": 500.0,
          "window_size": "1h",
          "webhook_url": "https://hooks.example.com/alert"
      }

      Response 201:
      {
          "id": 1,
          "name": "agent_latency_sla",
          ...
      }

      Response 400: {"error": "..."}
      Response 409: {"error": "Rule with name already exists"}
      """
      ...

  @slas_bp.route("", methods=["GET"])
  def list_sla_rules() -> tuple[dict, int]:
      """
      GET /api/slas?service=<name>&active=<bool>

      Response 200:
      {
          "rules": [...],
          "total": 5
      }
      """
      ...

  @slas_bp.route("/<int:rule_id>", methods=["PUT"])
  def update_sla_rule(rule_id: int) -> tuple[dict, int]:
      """
      PUT /api/slas/<rule_id>

      Update SLA rule fields (threshold, webhook_url, is_active, etc.)

      Response 200: Updated rule
      Response 404: {"error": "Rule not found"}
      """
      ...

  @slas_bp.route("/<int:rule_id>", methods=["DELETE"])
  def delete_sla_rule(rule_id: int) -> tuple[dict, int]:
      """
      DELETE /api/slas/<rule_id>

      Response 204: No content
      Response 404: {"error": "Rule not found"}
      """
      ...

  @slas_bp.route("/violations", methods=["GET"])
  def get_violations() -> tuple[dict, int]:
      """
      GET /api/slas/violations?service=<name>&rule_id=<id>&limit=<int>

      Response 200:
      {
          "violations": [
              {
                  "id": 1,
                  "rule_id": 1,
                  "rule_name": "agent_latency_sla",
                  "observed_value": 650.0,
                  "threshold": 500.0,
                  "window_start": "...",
                  "window_end": "...",
                  "webhook_dispatched": true,
                  "detected_at": "..."
              }
          ],
          "total": 12
      }
      """
      ...
  ```
- **Dependencies:**
  - `app.services.sla_engine.SLAEngine` (this task)
  - `app.db` session (Task 3)

### `app/services/sla_engine.py`
- **Responsibilities:** SLA rule CRUD, evaluation against metrics, violation recording with deduplication, and webhook dispatch with retry.
- **Public Interface:**
  ```python
  from typing import Optional
  from sqlalchemy.orm import Session

  class SLAEngine:
      VALID_OPERATORS: list[str] = ["lt", "gt", "lte", "gte"]
      VALID_METRICS: list[str] = ["latency_p50", "latency_p95", "latency_p99", "error_rate", "throughput"]
      MAX_WEBHOOK_RETRIES: int = 3
      WEBHOOK_TIMEOUT: int = 10  # seconds

      def __init__(self, session: Session) -> None:
          """Initialize with a SQLAlchemy session."""
          ...

      def create_rule(self, rule_data: dict) -> dict:
          """
          Create a new SLA rule.

          Args:
              rule_data: Dict with name, service_name, metric_name, operator,
                         threshold, window_size, webhook_url (optional)

          Returns:
              Created rule as dict

          Raises:
              ValueError: If rule_data is invalid
              IntegrityError: If rule name already exists
          """
          ...

      def list_rules(
          self, service_name: Optional[str] = None, active_only: bool = True
      ) -> tuple[list[dict], int]:
          """
          List SLA rules with optional filtering.
          Returns (rules, total_count)
          """
          ...

      def update_rule(self, rule_id: int, updates: dict) -> Optional[dict]:
          """
          Update an existing SLA rule.
          Returns updated rule dict, or None if not found.
          """
          ...

      def delete_rule(self, rule_id: int) -> bool:
          """
          Delete an SLA rule.
          Returns True if deleted, False if not found.
          """
          ...

      def evaluate_rules(self) -> list[dict]:
          """
          Evaluate all active SLA rules against current metrics.

          For each active rule:
          1. Query latest metric value for the rule's service/metric/window
          2. Compare against threshold using rule's operator
          3. If violated: persist violation, dispatch webhook
          4. Deduplicate: skip if same violation detected within last window period

          Returns:
              List of new violation dicts
          """
          ...

      def get_violations(
          self,
          service_name: Optional[str] = None,
          rule_id: Optional[int] = None,
          limit: int = 50,
      ) -> tuple[list[dict], int]:
          """
          Query SLA violations with filters.
          Returns (violations, total_count)
          """
          ...

      def _check_threshold(self, value: float, operator: str, threshold: float) -> bool:
          """
          Check if a value violates the SLA threshold.
          Returns True if violated.
          Operators: lt (value should be < threshold), gt, lte, gte
          """
          ...

      def _dispatch_webhook(self, url: str, payload: dict) -> Optional[int]:
          """
          Send webhook notification with retry logic.
          Retries up to MAX_WEBHOOK_RETRIES times with exponential backoff.
          Returns HTTP status code, or None if all retries failed.
          """
          ...

      def _deduplicate_violation(self, rule_id: int, window_start: datetime) -> bool:
          """
          Check if this violation was already recorded for the same window.
          Returns True if duplicate (should be skipped).
          """
          ...
  ```
- **Dependencies:**
  - `app.models.sla.SLARule` (Task 2)
  - `app.models.sla.SLAViolation` (Task 2)
  - `app.models.metric.MetricRollup` (Task 2) — for reading latest metrics
  - `requests` library — for webhook dispatch
  - `sqlalchemy.orm.Session`

### `app/workers/sla_worker.py`
- **Responsibilities:** Background worker that evaluates SLA rules on a configurable polling interval.
- **Public Interface:**
  ```python
  def run_sla_worker(poll_interval: int = 60) -> None:
      """
      Start the SLA evaluation background worker.

      Runs in an infinite loop:
      1. Create a new DB session
      2. Call SLAEngine.evaluate_rules()
      3. Log violations found
      4. Sleep for poll_interval seconds

      Args:
          poll_interval: Seconds between evaluation cycles
      """
      ...

  if __name__ == "__main__":
      # Entry point: python -m app.workers.sla_worker
      run_sla_worker()
  ```
- **Dependencies:**
  - `app.services.sla_engine.SLAEngine` (this task)
  - `app.config.Config.SLA_POLL_INTERVAL` (Task 2)
  - `app.create_app` (Task 3) — for app context

## Dependency Contracts (Read-Only)

### From Task 2: `app/models/sla.py`
```python
class SLARule(Base):
    __tablename__ = "sla_rules"
    id: Mapped[int]
    name: Mapped[str]
    service_name: Mapped[str]
    metric_name: Mapped[str]
    operator: Mapped[str]
    threshold: Mapped[float]
    window_size: Mapped[str]
    webhook_url: Mapped[Optional[str]]
    is_active: Mapped[bool]
    created_at: Mapped[datetime]
    violations: Mapped[List["SLAViolation"]]

class SLAViolation(Base):
    __tablename__ = "sla_violations"
    id: Mapped[int]
    rule_id: Mapped[int]
    observed_value: Mapped[float]
    threshold: Mapped[float]
    window_start: Mapped[datetime]
    window_end: Mapped[datetime]
    webhook_dispatched: Mapped[bool]
    webhook_response_code: Mapped[Optional[int]]
    deduplicated: Mapped[bool]
    detected_at: Mapped[datetime]
    rule: Mapped["SLARule"]
```

### From Task 2: `app/models/metric.py`
```python
class MetricRollup(Base):
    __tablename__ = "metric_rollups"
    id: Mapped[int]
    service_name: Mapped[str]
    window_size: Mapped[str]
    p50_latency_ms: Mapped[float]
    p95_latency_ms: Mapped[float]
    p99_latency_ms: Mapped[float]
    error_rate: Mapped[float]
    throughput: Mapped[int]
```

### From Task 2: `app/config.py`
```python
class Config:
    SLA_POLL_INTERVAL: int  # seconds, default 60
```

### From Task 3: `app/__init__.py`
```python
db: SQLAlchemy
def create_app(config_class=None) -> Flask: ...
```

### From Task 3: Blueprint Registration
The `slas_bp` blueprint is registered by `create_app()` in `app/__init__.py`.
