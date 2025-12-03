# Task 4: Trace Ingestion API

## System Overview

This task implements the trace ingestion pipeline — the core write path of AgentPulse. It provides a REST endpoint (`POST /api/traces`) that accepts OpenTelemetry-compatible trace payloads, validates and parses spans, persists them with idempotent deduplication, and supports parent-child span hierarchy queries via recursive CTEs. All downstream features (metrics, anomalies, SLAs, test generation) consume the trace data this task writes.

## Files to Implement

### `app/api/traces.py`
- **Responsibilities:** Flask blueprint defining trace ingestion REST endpoints. Validates incoming JSON payloads, delegates to `TraceIngestionService`, and returns appropriate HTTP responses.
- **Public Interface:**
  ```python
  from flask import Blueprint

  traces_bp = Blueprint("traces", __name__, url_prefix="/api/traces")

  @traces_bp.route("", methods=["POST"])
  def ingest_traces() -> tuple[dict, int]:
      """
      POST /api/traces
      Accept: application/json

      Request body:
      {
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
      }

      Response 201:
      {
          "traceId": "abc123",
          "spansIngested": 5,
          "spansDeduplicated": 0
      }

      Response 400: {"error": "..."}
      """
      ...

  @traces_bp.route("/<trace_id>", methods=["GET"])
  def get_trace(trace_id: str) -> tuple[dict, int]:
      """
      GET /api/traces/<trace_id>

      Response 200: Full trace with hierarchical span tree
      Response 404: {"error": "Trace not found"}
      """
      ...

  @traces_bp.route("/<trace_id>/spans", methods=["GET"])
  def get_trace_spans(trace_id: str) -> tuple[dict, int]:
      """
      GET /api/traces/<trace_id>/spans

      Response 200: Flat list of spans for a trace
      Response 404: {"error": "Trace not found"}
      """
      ...
  ```
- **Dependencies:**
  - `app.services.trace_ingestion.TraceIngestionService` (this task)
  - `app.db` session (Task 3)

### `app/services/trace_ingestion.py`
- **Responsibilities:** Core business logic for trace ingestion: payload validation, span deduplication via trace/span ID uniqueness, batch upsert, and recursive CTE for span hierarchy retrieval.
- **Public Interface:**
  ```python
  from typing import Optional
  from sqlalchemy.orm import Session

  class TraceIngestionService:
      def __init__(self, session: Session) -> None:
          """Initialize with a SQLAlchemy session."""
          ...

      def ingest_trace(self, payload: dict) -> dict:
          """
          Parse and persist an OpenTelemetry-compatible trace payload.

          Args:
              payload: Dict with keys 'traceId', 'serviceName', 'spans'

          Returns:
              {
                  "traceId": str,
                  "spansIngested": int,
                  "spansDeduplicated": int
              }

          Raises:
              ValueError: If payload is malformed or missing required fields
          """
          ...

      def get_trace(self, trace_id: str) -> Optional[dict]:
          """
          Retrieve a trace with its full span hierarchy.

          Returns:
              Dict with trace metadata and nested span tree, or None if not found.
              Uses recursive CTE to build parent-child span hierarchy.
          """
          ...

      def get_trace_spans(self, trace_id: str) -> Optional[list[dict]]:
          """
          Retrieve flat list of spans for a trace.

          Returns:
              List of span dicts, or None if trace not found.
          """
          ...

      def _deduplicate_spans(self, trace_id: str, spans: list[dict]) -> tuple[list[dict], int]:
          """
          Filter out spans that already exist in the database.

          Returns:
              (new_spans, deduplicated_count)
          """
          ...

      def _build_span_tree(self, spans: list[dict]) -> list[dict]:
          """
          Build hierarchical span tree from flat span list.
          Root spans (parent_span_id is None) are top-level nodes.
          """
          ...
  ```
- **Dependencies:**
  - `app.models.trace.Trace` (Task 2)
  - `app.models.trace.Span` (Task 2)
  - `sqlalchemy.orm.Session`

## Dependency Contracts (Read-Only)

### From Task 2: `app/models/trace.py`
```python
class Trace(Base):
    __tablename__ = "traces"
    id: Mapped[str]              # trace_id
    service_name: Mapped[str]
    start_time: Mapped[datetime]
    end_time: Mapped[Optional[datetime]]
    status: Mapped[str]
    created_at: Mapped[datetime]
    spans: Mapped[List["Span"]]

class Span(Base):
    __tablename__ = "spans"
    id: Mapped[str]                        # span_id
    trace_id: Mapped[str]                  # FK -> traces.id
    parent_span_id: Mapped[Optional[str]]  # FK -> spans.id
    operation_name: Mapped[str]
    service_name: Mapped[str]
    start_time: Mapped[datetime]
    end_time: Mapped[datetime]
    duration_ms: Mapped[float]
    status: Mapped[str]
    attributes: Mapped[Optional[dict]]
    created_at: Mapped[datetime]
    trace: Mapped["Trace"]
    children: Mapped[List["Span"]]
```

### From Task 3: `app/__init__.py`
```python
db: SQLAlchemy  # Module-level SQLAlchemy instance

def create_app(config_class=None) -> Flask: ...
```

### From Task 3: Blueprint Registration
The `traces_bp` blueprint must be importable from `app.api.traces` and will be registered by `create_app()` in `app/__init__.py`.
