# Task 2: Configuration, Database Models & Migrations

## System Overview

This task implements the environment-based configuration system and all SQLAlchemy ORM models that define the data layer for AgentPulse. It also produces the PostgreSQL migration SQL with table schemas, indexes, and materialized views for precomputed metrics rollups. Every other task depends on these models and config for database access.

## Files to Implement

### `app/config.py`
- **Responsibilities:** Load configuration from environment variables with sensible defaults. Provide a single `Config` class used throughout the application.
- **Public Interface:**
  ```python
  class Config:
      SQLALCHEMY_DATABASE_URI: str  # from DATABASE_URL env var
      SQLALCHEMY_TRACK_MODIFICATIONS: bool  # False
      REDIS_URL: str  # from REDIS_URL env var
      LLM_API_KEY: str  # from LLM_API_KEY env var
      LLM_API_URL: str  # from LLM_API_URL env var
      ANOMALY_POLL_INTERVAL: int  # seconds, default 60
      SLA_POLL_INTERVAL: int  # seconds, default 60
      TESTING: bool  # default False

  class TestConfig(Config):
      TESTING: bool  # True
      SQLALCHEMY_DATABASE_URI: str  # sqlite:///:memory:
  ```
- **Dependencies:** `python-dotenv`, `os` stdlib
- **Example Usage:**
  ```python
  from app.config import Config
  app.config.from_object(Config)
  ```

### `app/models/trace.py`
- **Responsibilities:** Define `Trace` and `Span` SQLAlchemy models with parent-child span hierarchy.
- **Public Interface:**
  ```python
  from sqlalchemy.orm import DeclarativeBase

  class Base(DeclarativeBase):
      pass

  class Trace(Base):
      __tablename__ = "traces"
      id: Mapped[str]              # PK, trace_id from OpenTelemetry payload
      service_name: Mapped[str]
      start_time: Mapped[datetime]
      end_time: Mapped[Optional[datetime]]
      status: Mapped[str]          # "ok", "error"
      created_at: Mapped[datetime] # server default now()
      spans: Mapped[List["Span"]]  # relationship

  class Span(Base):
      __tablename__ = "spans"
      id: Mapped[str]                     # PK, span_id
      trace_id: Mapped[str]               # FK -> traces.id
      parent_span_id: Mapped[Optional[str]]  # FK -> spans.id (nullable for root)
      operation_name: Mapped[str]
      service_name: Mapped[str]
      start_time: Mapped[datetime]
      end_time: Mapped[datetime]
      duration_ms: Mapped[float]          # computed: end_time - start_time
      status: Mapped[str]                 # "ok", "error"
      attributes: Mapped[Optional[dict]]  # JSON column for span tags/attributes
      created_at: Mapped[datetime]

      trace: Mapped["Trace"]              # relationship back to Trace
      children: Mapped[List["Span"]]      # self-referential relationship
  ```
- **Dependencies:** `sqlalchemy`
- **Example Usage:**
  ```python
  from app.models.trace import Trace, Span, Base
  span = Span(id="span-1", trace_id="trace-1", operation_name="llm_call", ...)
  ```

### `app/models/anomaly.py`
- **Responsibilities:** Define `Anomaly` model for storing detected anomalies.
- **Public Interface:**
  ```python
  class Anomaly(Base):
      __tablename__ = "anomalies"
      id: Mapped[int]                     # PK, autoincrement
      service_name: Mapped[str]
      metric_name: Mapped[str]            # "latency_p99", "error_rate", etc.
      anomaly_type: Mapped[str]           # "zscore", "ewma"
      score: Mapped[float]                # anomaly score (e.g., z-score value)
      threshold: Mapped[float]            # threshold that was exceeded
      observed_value: Mapped[float]       # actual metric value
      expected_value: Mapped[float]       # expected/baseline value
      window_start: Mapped[datetime]
      window_end: Mapped[datetime]
      detected_at: Mapped[datetime]       # server default now()
      is_deduplicated: Mapped[bool]       # False by default
  ```
- **Dependencies:** `sqlalchemy`, `app.models.trace.Base`

### `app/models/metric.py`
- **Responsibilities:** Define `MetricRollup` model representing precomputed metrics from materialized views.
- **Public Interface:**
  ```python
  class MetricRollup(Base):
      __tablename__ = "metric_rollups"
      id: Mapped[int]                     # PK, autoincrement
      service_name: Mapped[str]
      window_size: Mapped[str]            # "1m", "5m", "1h", "24h"
      window_start: Mapped[datetime]
      window_end: Mapped[datetime]
      p50_latency_ms: Mapped[float]
      p95_latency_ms: Mapped[float]
      p99_latency_ms: Mapped[float]
      error_rate: Mapped[float]           # 0.0 - 1.0
      throughput: Mapped[int]             # request count in window
      created_at: Mapped[datetime]
  ```
- **Dependencies:** `sqlalchemy`, `app.models.trace.Base`

### `app/models/sla.py`
- **Responsibilities:** Define `SLARule` and `SLAViolation` models.
- **Public Interface:**
  ```python
  class SLARule(Base):
      __tablename__ = "sla_rules"
      id: Mapped[int]                     # PK, autoincrement
      name: Mapped[str]                   # unique rule name
      service_name: Mapped[str]
      metric_name: Mapped[str]            # "latency_p99", "error_rate", etc.
      operator: Mapped[str]               # "lt", "gt", "lte", "gte"
      threshold: Mapped[float]
      window_size: Mapped[str]            # "1m", "5m", "1h", "24h"
      webhook_url: Mapped[Optional[str]]
      is_active: Mapped[bool]             # default True
      created_at: Mapped[datetime]
      violations: Mapped[List["SLAViolation"]]

  class SLAViolation(Base):
      __tablename__ = "sla_violations"
      id: Mapped[int]                     # PK, autoincrement
      rule_id: Mapped[int]                # FK -> sla_rules.id
      observed_value: Mapped[float]
      threshold: Mapped[float]
      window_start: Mapped[datetime]
      window_end: Mapped[datetime]
      webhook_dispatched: Mapped[bool]    # default False
      webhook_response_code: Mapped[Optional[int]]
      deduplicated: Mapped[bool]          # default False
      detected_at: Mapped[datetime]

      rule: Mapped["SLARule"]             # relationship
  ```
- **Dependencies:** `sqlalchemy`, `app.models.trace.Base`

### `migrations/schema.sql`
- **Responsibilities:** Full PostgreSQL DDL: CREATE TABLE statements for all models, indexes on foreign keys and frequently queried columns, and materialized views for metrics rollups.
- **Public Interface:**
  - Tables: `traces`, `spans`, `anomalies`, `metric_rollups`, `sla_rules`, `sla_violations`
  - Indexes: `idx_spans_trace_id`, `idx_spans_parent_span_id`, `idx_spans_service_name`, `idx_anomalies_service_name`, `idx_sla_violations_rule_id`
  - Materialized Views: `mv_metrics_1m`, `mv_metrics_5m`, `mv_metrics_1h`, `mv_metrics_24h` — each computing p50/p95/p99 latencies, error_rate, throughput from `spans` table using `percentile_cont` window functions
- **Dependencies:** None (raw SQL)

## Dependency Contracts (Read-Only)

None. This task defines the foundational data layer that other tasks import from.
