-- AgentPulse PostgreSQL Schema
-- Tables, indexes, and materialized views for the observability platform

-- ============================================================
-- TABLES
-- ============================================================

CREATE TABLE IF NOT EXISTS traces (
    id          VARCHAR(255) PRIMARY KEY,
    service_name VARCHAR(255) NOT NULL,
    start_time  TIMESTAMP NOT NULL,
    end_time    TIMESTAMP,
    status      VARCHAR(50) NOT NULL DEFAULT 'ok',
    created_at  TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS spans (
    id              VARCHAR(255) PRIMARY KEY,
    trace_id        VARCHAR(255) NOT NULL REFERENCES traces(id) ON DELETE CASCADE,
    parent_span_id  VARCHAR(255) REFERENCES spans(id) ON DELETE SET NULL,
    operation_name  VARCHAR(255) NOT NULL,
    service_name    VARCHAR(255) NOT NULL,
    start_time      TIMESTAMP NOT NULL,
    end_time        TIMESTAMP NOT NULL,
    duration_ms     DOUBLE PRECISION NOT NULL,
    status          VARCHAR(50) NOT NULL DEFAULT 'ok',
    attributes      JSONB,
    created_at      TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS anomalies (
    id              SERIAL PRIMARY KEY,
    service_name    VARCHAR(255) NOT NULL,
    metric_name     VARCHAR(255) NOT NULL,
    anomaly_type    VARCHAR(50) NOT NULL,
    score           DOUBLE PRECISION NOT NULL,
    threshold       DOUBLE PRECISION NOT NULL,
    observed_value  DOUBLE PRECISION NOT NULL,
    expected_value  DOUBLE PRECISION NOT NULL,
    window_start    TIMESTAMP NOT NULL,
    window_end      TIMESTAMP NOT NULL,
    detected_at     TIMESTAMP NOT NULL DEFAULT NOW(),
    is_deduplicated BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE IF NOT EXISTS metric_rollups (
    id              SERIAL PRIMARY KEY,
    service_name    VARCHAR(255) NOT NULL,
    window_size     VARCHAR(10) NOT NULL,
    window_start    TIMESTAMP NOT NULL,
    window_end      TIMESTAMP NOT NULL,
    p50_latency_ms  DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    p95_latency_ms  DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    p99_latency_ms  DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    error_rate      DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    throughput      INTEGER NOT NULL DEFAULT 0,
    created_at      TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS sla_rules (
    id              SERIAL PRIMARY KEY,
    name            VARCHAR(255) NOT NULL UNIQUE,
    service_name    VARCHAR(255) NOT NULL,
    metric_name     VARCHAR(255) NOT NULL,
    operator        VARCHAR(10) NOT NULL,
    threshold       DOUBLE PRECISION NOT NULL,
    window_size     VARCHAR(10) NOT NULL,
    webhook_url     TEXT,
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS sla_violations (
    id                    SERIAL PRIMARY KEY,
    rule_id               INTEGER NOT NULL REFERENCES sla_rules(id) ON DELETE CASCADE,
    observed_value        DOUBLE PRECISION NOT NULL,
    threshold             DOUBLE PRECISION NOT NULL,
    window_start          TIMESTAMP NOT NULL,
    window_end            TIMESTAMP NOT NULL,
    webhook_dispatched    BOOLEAN NOT NULL DEFAULT FALSE,
    webhook_response_code INTEGER,
    deduplicated          BOOLEAN NOT NULL DEFAULT FALSE,
    detected_at           TIMESTAMP NOT NULL DEFAULT NOW()
);

-- ============================================================
-- INDEXES
-- ============================================================

CREATE INDEX IF NOT EXISTS idx_spans_trace_id
    ON spans(trace_id);

CREATE INDEX IF NOT EXISTS idx_spans_parent_span_id
    ON spans(parent_span_id);

CREATE INDEX IF NOT EXISTS idx_spans_service_name
    ON spans(service_name);

CREATE INDEX IF NOT EXISTS idx_anomalies_service_name
    ON anomalies(service_name);

CREATE INDEX IF NOT EXISTS idx_sla_violations_rule_id
    ON sla_violations(rule_id);

-- Additional useful indexes
CREATE INDEX IF NOT EXISTS idx_spans_start_time
    ON spans(start_time);

CREATE INDEX IF NOT EXISTS idx_anomalies_detected_at
    ON anomalies(detected_at);

CREATE INDEX IF NOT EXISTS idx_metric_rollups_service_window
    ON metric_rollups(service_name, window_size, window_start);

-- ============================================================
-- MATERIALIZED VIEWS
-- ============================================================

-- 1-minute rollup view
CREATE MATERIALIZED VIEW IF NOT EXISTS mv_metrics_1m AS
SELECT
    service_name,
    date_trunc('minute', start_time)                                    AS window_start,
    date_trunc('minute', start_time) + INTERVAL '1 minute'             AS window_end,
    percentile_cont(0.50) WITHIN GROUP (ORDER BY duration_ms)          AS p50_latency_ms,
    percentile_cont(0.95) WITHIN GROUP (ORDER BY duration_ms)          AS p95_latency_ms,
    percentile_cont(0.99) WITHIN GROUP (ORDER BY duration_ms)          AS p99_latency_ms,
    COALESCE(
        SUM(CASE WHEN status = 'error' THEN 1 ELSE 0 END)::FLOAT / NULLIF(COUNT(*), 0),
        0.0
    )                                                                   AS error_rate,
    COUNT(*)                                                            AS throughput
FROM spans
GROUP BY service_name, date_trunc('minute', start_time)
WITH DATA;

-- 5-minute rollup view
CREATE MATERIALIZED VIEW IF NOT EXISTS mv_metrics_5m AS
SELECT
    service_name,
    date_trunc('hour', start_time) + INTERVAL '5 minutes' * FLOOR(
        DATE_PART('minute', start_time) / 5
    )                                                                   AS window_start,
    date_trunc('hour', start_time) + INTERVAL '5 minutes' * FLOOR(
        DATE_PART('minute', start_time) / 5
    ) + INTERVAL '5 minutes'                                            AS window_end,
    percentile_cont(0.50) WITHIN GROUP (ORDER BY duration_ms)          AS p50_latency_ms,
    percentile_cont(0.95) WITHIN GROUP (ORDER BY duration_ms)          AS p95_latency_ms,
    percentile_cont(0.99) WITHIN GROUP (ORDER BY duration_ms)          AS p99_latency_ms,
    COALESCE(
        SUM(CASE WHEN status = 'error' THEN 1 ELSE 0 END)::FLOAT / NULLIF(COUNT(*), 0),
        0.0
    )                                                                   AS error_rate,
    COUNT(*)                                                            AS throughput
FROM spans
GROUP BY
    service_name,
    date_trunc('hour', start_time) + INTERVAL '5 minutes' * FLOOR(
        DATE_PART('minute', start_time) / 5
    )
WITH DATA;

-- 1-hour rollup view
CREATE MATERIALIZED VIEW IF NOT EXISTS mv_metrics_1h AS
SELECT
    service_name,
    date_trunc('hour', start_time)                                      AS window_start,
    date_trunc('hour', start_time) + INTERVAL '1 hour'                 AS window_end,
    percentile_cont(0.50) WITHIN GROUP (ORDER BY duration_ms)          AS p50_latency_ms,
    percentile_cont(0.95) WITHIN GROUP (ORDER BY duration_ms)          AS p95_latency_ms,
    percentile_cont(0.99) WITHIN GROUP (ORDER BY duration_ms)          AS p99_latency_ms,
    COALESCE(
        SUM(CASE WHEN status = 'error' THEN 1 ELSE 0 END)::FLOAT / NULLIF(COUNT(*), 0),
        0.0
    )                                                                   AS error_rate,
    COUNT(*)                                                            AS throughput
FROM spans
GROUP BY service_name, date_trunc('hour', start_time)
WITH DATA;

-- 24-hour rollup view
CREATE MATERIALIZED VIEW IF NOT EXISTS mv_metrics_24h AS
SELECT
    service_name,
    date_trunc('day', start_time)                                       AS window_start,
    date_trunc('day', start_time) + INTERVAL '24 hours'                AS window_end,
    percentile_cont(0.50) WITHIN GROUP (ORDER BY duration_ms)          AS p50_latency_ms,
    percentile_cont(0.95) WITHIN GROUP (ORDER BY duration_ms)          AS p95_latency_ms,
    percentile_cont(0.99) WITHIN GROUP (ORDER BY duration_ms)          AS p99_latency_ms,
    COALESCE(
        SUM(CASE WHEN status = 'error' THEN 1 ELSE 0 END)::FLOAT / NULLIF(COUNT(*), 0),
        0.0
    )                                                                   AS error_rate,
    COUNT(*)                                                            AS throughput
FROM spans
GROUP BY service_name, date_trunc('day', start_time)
WITH DATA;

-- Indexes on materialized views for fast lookups
CREATE UNIQUE INDEX IF NOT EXISTS idx_mv_metrics_1m_service_window
    ON mv_metrics_1m(service_name, window_start);

CREATE UNIQUE INDEX IF NOT EXISTS idx_mv_metrics_5m_service_window
    ON mv_metrics_5m(service_name, window_start);

CREATE UNIQUE INDEX IF NOT EXISTS idx_mv_metrics_1h_service_window
    ON mv_metrics_1h(service_name, window_start);

CREATE UNIQUE INDEX IF NOT EXISTS idx_mv_metrics_24h_service_window
    ON mv_metrics_24h(service_name, window_start);
