"""
Prometheus instrumentation for AgentPulse.
Defines all Prometheus metrics and provides setup_prometheus() to register
the /metrics endpoint and before/after request hooks.
"""
import time

from flask import Flask, request, Response
from prometheus_client import (
    Counter,
    Histogram,
    generate_latest,
    CONTENT_TYPE_LATEST,
    REGISTRY,
)


def _get_or_create_counter(name, doc, labelnames=()):
    """Return existing Counter from registry or create a new one."""
    for col in list(REGISTRY._names_to_collectors.values()):
        if isinstance(col, Counter) and col._name == name:
            return col
    return Counter(name, doc, labelnames)


def _get_or_create_histogram(name, doc, labelnames=()):
    """Return existing Histogram from registry or create a new one."""
    for col in list(REGISTRY._names_to_collectors.values()):
        if isinstance(col, Histogram) and col._name == name:
            return col
    return Histogram(name, doc, labelnames)


# ---------------------------------------------------------------------------
# HTTP request metrics
# ---------------------------------------------------------------------------

REQUEST_COUNT = _get_or_create_counter(
    "agentpulse_http_requests_total",
    "Total HTTP requests",
    ["method", "endpoint", "status_code"],
)

REQUEST_LATENCY = _get_or_create_histogram(
    "agentpulse_http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["method", "endpoint"],
)

# ---------------------------------------------------------------------------
# Trace ingestion metrics
# ---------------------------------------------------------------------------

TRACES_INGESTED = _get_or_create_counter(
    "agentpulse_traces_ingested_total",
    "Total traces ingested",
)

SPANS_INGESTED = _get_or_create_counter(
    "agentpulse_spans_ingested_total",
    "Total spans ingested",
)

SPANS_DEDUPLICATED = _get_or_create_counter(
    "agentpulse_spans_deduplicated_total",
    "Total spans deduplicated",
)

# ---------------------------------------------------------------------------
# Anomaly detection metrics
# ---------------------------------------------------------------------------

ANOMALIES_DETECTED = _get_or_create_counter(
    "agentpulse_anomalies_detected_total",
    "Total anomalies detected",
    ["service_name", "anomaly_type"],
)

# ---------------------------------------------------------------------------
# SLA metrics
# ---------------------------------------------------------------------------

SLA_VIOLATIONS = _get_or_create_counter(
    "agentpulse_sla_violations_total",
    "Total SLA violations",
    ["service_name", "rule_name"],
)

SLA_WEBHOOKS_DISPATCHED = _get_or_create_counter(
    "agentpulse_sla_webhooks_dispatched_total",
    "Total SLA webhooks dispatched",
    ["status"],
)


# ---------------------------------------------------------------------------
# Flask integration
# ---------------------------------------------------------------------------

def setup_prometheus(app: Flask) -> None:
    """
    Register Prometheus middleware with the Flask app.

    Adds before_request/after_request hooks for request metrics and
    registers /metrics endpoint serving Prometheus exposition format.
    """

    @app.before_request
    def _start_timer():
        request._prometheus_start_time = time.time()

    @app.after_request
    def _record_request_metrics(response):
        start = getattr(request, "_prometheus_start_time", None)
        if start is not None:
            elapsed = time.time() - start
            endpoint = request.endpoint or request.path
            REQUEST_LATENCY.labels(
                method=request.method,
                endpoint=endpoint,
            ).observe(elapsed)
            REQUEST_COUNT.labels(
                method=request.method,
                endpoint=endpoint,
                status_code=str(response.status_code),
            ).inc()
        return response

    @app.route("/metrics")
    def _metrics():
        data = generate_latest(REGISTRY)
        return Response(data, mimetype=CONTENT_TYPE_LATEST)
