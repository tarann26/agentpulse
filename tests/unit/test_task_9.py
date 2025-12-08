"""
Tests for Task 9: Prometheus instrumentation, /metrics endpoint,
prometheus.yml scrape config, and GitHub Actions CI workflow.
"""
import os
import sys
import yaml
import importlib
import pytest
from unittest.mock import MagicMock

# Mock unavailable dependencies that other app modules may import,
# so that importing app.metrics does not fail due to missing packages.
for _mod in (
    "flask_sqlalchemy",
    "psycopg2",
    "psycopg2.extras",
    "redis",
    "sklearn",
    "sklearn.metrics",
    "sklearn.metrics.pairwise",
    "sqlalchemy",
    "sqlalchemy.orm",
    "sqlalchemy.ext",
    "sqlalchemy.ext.declarative",
    "app.config",
    "app.cache",
    "app.models",
    "app.models.trace",
    "app.api",
    "app.api.testgen",
    "app.services",
):
    if _mod not in sys.modules:
        sys.modules[_mod] = MagicMock()


# ---------------------------------------------------------------------------
# Test: app/metrics.py — metric objects exist and are correct types
# ---------------------------------------------------------------------------

def test_metrics_module_imports():
    """app/metrics.py must be importable without errors."""
    import app.metrics as m
    assert m is not None


def test_request_count_is_counter():
    """REQUEST_COUNT must be a Prometheus Counter."""
    from prometheus_client import Counter
    import app.metrics as m
    assert isinstance(m.REQUEST_COUNT, Counter)


def test_request_count_has_labels():
    """REQUEST_COUNT must have method, endpoint, status_code labels."""
    import app.metrics as m
    # Accessing _labelnames is a stable internal attr on prometheus_client Counter
    labels = m.REQUEST_COUNT._labelnames
    assert "method" in labels
    assert "endpoint" in labels
    assert "status_code" in labels


def test_request_latency_is_histogram():
    """REQUEST_LATENCY must be a Prometheus Histogram."""
    from prometheus_client import Histogram
    import app.metrics as m
    assert isinstance(m.REQUEST_LATENCY, Histogram)


def test_request_latency_has_labels():
    """REQUEST_LATENCY must have method, endpoint labels."""
    import app.metrics as m
    labels = m.REQUEST_LATENCY._labelnames
    assert "method" in labels
    assert "endpoint" in labels


def test_traces_ingested_is_counter():
    """TRACES_INGESTED must be a Prometheus Counter."""
    from prometheus_client import Counter
    import app.metrics as m
    assert isinstance(m.TRACES_INGESTED, Counter)


def test_traces_ingested_no_labels():
    """TRACES_INGESTED must have no labels."""
    import app.metrics as m
    assert len(m.TRACES_INGESTED._labelnames) == 0


def test_spans_ingested_is_counter():
    """SPANS_INGESTED must be a Prometheus Counter."""
    from prometheus_client import Counter
    import app.metrics as m
    assert isinstance(m.SPANS_INGESTED, Counter)


def test_spans_deduplicated_is_counter():
    """SPANS_DEDUPLICATED must be a Prometheus Counter."""
    from prometheus_client import Counter
    import app.metrics as m
    assert isinstance(m.SPANS_DEDUPLICATED, Counter)


def test_anomalies_detected_is_counter():
    """ANOMALIES_DETECTED must be a Prometheus Counter."""
    from prometheus_client import Counter
    import app.metrics as m
    assert isinstance(m.ANOMALIES_DETECTED, Counter)


def test_anomalies_detected_has_labels():
    """ANOMALIES_DETECTED must have service_name, anomaly_type labels."""
    import app.metrics as m
    labels = m.ANOMALIES_DETECTED._labelnames
    assert "service_name" in labels
    assert "anomaly_type" in labels


def test_sla_violations_is_counter():
    """SLA_VIOLATIONS must be a Prometheus Counter."""
    from prometheus_client import Counter
    import app.metrics as m
    assert isinstance(m.SLA_VIOLATIONS, Counter)


def test_sla_violations_has_labels():
    """SLA_VIOLATIONS must have service_name, rule_name labels."""
    import app.metrics as m
    labels = m.SLA_VIOLATIONS._labelnames
    assert "service_name" in labels
    assert "rule_name" in labels


def test_sla_webhooks_dispatched_is_counter():
    """SLA_WEBHOOKS_DISPATCHED must be a Prometheus Counter."""
    from prometheus_client import Counter
    import app.metrics as m
    assert isinstance(m.SLA_WEBHOOKS_DISPATCHED, Counter)


def test_sla_webhooks_dispatched_has_status_label():
    """SLA_WEBHOOKS_DISPATCHED must have a 'status' label."""
    import app.metrics as m
    labels = m.SLA_WEBHOOKS_DISPATCHED._labelnames
    assert "status" in labels


def test_setup_prometheus_is_callable():
    """setup_prometheus must be a callable function."""
    import app.metrics as m
    assert callable(m.setup_prometheus)


def test_setup_prometheus_registers_metrics_endpoint():
    """setup_prometheus must register a /metrics route on the Flask app."""
    from flask import Flask
    import app.metrics as m
    app = Flask(__name__)
    m.setup_prometheus(app)
    rules = [str(rule) for rule in app.url_map.iter_rules()]
    assert "/metrics" in rules


def test_metrics_endpoint_returns_prometheus_text():
    """The /metrics endpoint must return content in Prometheus text format."""
    from flask import Flask
    import app.metrics as m
    application = Flask(__name__)
    m.setup_prometheus(application)
    client = application.test_client()
    resp = client.get("/metrics")
    assert resp.status_code == 200
    # Prometheus exposition format always contains # HELP or # TYPE lines
    body = resp.data.decode("utf-8")
    assert "# HELP" in body or "# TYPE" in body


def test_request_count_metric_name():
    """REQUEST_COUNT must use the correct metric name."""
    import app.metrics as m
    # _name is the metric name without _total suffix
    assert "agentpulse_http_requests" in m.REQUEST_COUNT._name


def test_request_latency_metric_name():
    """REQUEST_LATENCY must use the correct metric name."""
    import app.metrics as m
    assert "agentpulse_http_request_duration_seconds" in m.REQUEST_LATENCY._name


def test_traces_ingested_metric_name():
    """TRACES_INGESTED must use the correct metric name."""
    import app.metrics as m
    assert "agentpulse_traces_ingested" in m.TRACES_INGESTED._name


def test_spans_ingested_metric_name():
    """SPANS_INGESTED must use the correct metric name."""
    import app.metrics as m
    assert "agentpulse_spans_ingested" in m.SPANS_INGESTED._name


def test_spans_deduplicated_metric_name():
    """SPANS_DEDUPLICATED must use the correct metric name."""
    import app.metrics as m
    assert "agentpulse_spans_deduplicated" in m.SPANS_DEDUPLICATED._name


def test_anomalies_detected_metric_name():
    """ANOMALIES_DETECTED must use the correct metric name."""
    import app.metrics as m
    assert "agentpulse_anomalies_detected" in m.ANOMALIES_DETECTED._name


def test_sla_violations_metric_name():
    """SLA_VIOLATIONS must use the correct metric name."""
    import app.metrics as m
    assert "agentpulse_sla_violations" in m.SLA_VIOLATIONS._name


def test_sla_webhooks_dispatched_metric_name():
    """SLA_WEBHOOKS_DISPATCHED must use the correct metric name."""
    import app.metrics as m
    assert "agentpulse_sla_webhooks_dispatched" in m.SLA_WEBHOOKS_DISPATCHED._name


# ---------------------------------------------------------------------------
# Test: prometheus.yml — valid YAML with required scrape config
# ---------------------------------------------------------------------------

PROMETHEUS_YML = os.path.join(
    os.path.dirname(__file__), "..", "..", "prometheus.yml"
)


def test_prometheus_yml_exists():
    """prometheus.yml must exist at the project root."""
    assert os.path.isfile(PROMETHEUS_YML), f"prometheus.yml not found at {PROMETHEUS_YML}"


def test_prometheus_yml_is_valid_yaml():
    """prometheus.yml must be valid YAML."""
    with open(PROMETHEUS_YML) as f:
        data = yaml.safe_load(f)
    assert isinstance(data, dict)


def test_prometheus_yml_has_global_scrape_interval():
    """prometheus.yml must have a global scrape_interval."""
    with open(PROMETHEUS_YML) as f:
        data = yaml.safe_load(f)
    assert "global" in data
    assert "scrape_interval" in data["global"]


def test_prometheus_yml_has_scrape_configs():
    """prometheus.yml must have a scrape_configs list."""
    with open(PROMETHEUS_YML) as f:
        data = yaml.safe_load(f)
    assert "scrape_configs" in data
    assert isinstance(data["scrape_configs"], list)
    assert len(data["scrape_configs"]) > 0


def test_prometheus_yml_has_agentpulse_job():
    """prometheus.yml must have an agentpulse scrape job."""
    with open(PROMETHEUS_YML) as f:
        data = yaml.safe_load(f)
    job_names = [job.get("job_name") for job in data["scrape_configs"]]
    assert "agentpulse" in job_names


def test_prometheus_yml_agentpulse_job_has_target():
    """The agentpulse job must target app:5000."""
    with open(PROMETHEUS_YML) as f:
        data = yaml.safe_load(f)
    agentpulse_job = next(
        j for j in data["scrape_configs"] if j.get("job_name") == "agentpulse"
    )
    static_configs = agentpulse_job.get("static_configs", [])
    assert len(static_configs) > 0
    targets = static_configs[0].get("targets", [])
    assert "app:5000" in targets


def test_prometheus_yml_agentpulse_job_has_metrics_path():
    """The agentpulse job must use /metrics as metrics_path."""
    with open(PROMETHEUS_YML) as f:
        data = yaml.safe_load(f)
    agentpulse_job = next(
        j for j in data["scrape_configs"] if j.get("job_name") == "agentpulse"
    )
    assert agentpulse_job.get("metrics_path") == "/metrics"


# ---------------------------------------------------------------------------
# Test: .github/workflows/test.yml — valid CI workflow
# ---------------------------------------------------------------------------

WORKFLOW_YML = os.path.join(
    os.path.dirname(__file__), "..", "..", ".github", "workflows", "test.yml"
)


def test_workflow_yml_exists():
    """.github/workflows/test.yml must exist."""
    assert os.path.isfile(WORKFLOW_YML), f"test.yml not found at {WORKFLOW_YML}"


def test_workflow_yml_is_valid_yaml():
    """.github/workflows/test.yml must be valid YAML."""
    with open(WORKFLOW_YML) as f:
        data = yaml.safe_load(f)
    assert isinstance(data, dict)


def test_workflow_yml_has_name():
    """The workflow must have a name field."""
    with open(WORKFLOW_YML) as f:
        data = yaml.safe_load(f)
    assert "name" in data
    assert isinstance(data["name"], str)
    assert len(data["name"]) > 0


def test_workflow_yml_triggers_on_push_to_main():
    """The workflow must trigger on push to main branch."""
    with open(WORKFLOW_YML) as f:
        data = yaml.safe_load(f)
    on_section = data.get("on", {})
    push = on_section.get("push", {})
    branches = push.get("branches", [])
    assert "main" in branches


def test_workflow_yml_triggers_on_pr_to_main():
    """The workflow must trigger on pull_request to main branch."""
    with open(WORKFLOW_YML) as f:
        data = yaml.safe_load(f)
    on_section = data.get("on", {})
    pr = on_section.get("pull_request", {})
    branches = pr.get("branches", [])
    assert "main" in branches


def test_workflow_yml_has_test_job():
    """The workflow must have a 'test' job."""
    with open(WORKFLOW_YML) as f:
        data = yaml.safe_load(f)
    jobs = data.get("jobs", {})
    assert "test" in jobs


def test_workflow_yml_test_job_runs_on_ubuntu():
    """The test job must run on ubuntu-latest."""
    with open(WORKFLOW_YML) as f:
        data = yaml.safe_load(f)
    test_job = data["jobs"]["test"]
    assert test_job.get("runs-on") == "ubuntu-latest"


def test_workflow_yml_has_checkout_step():
    """The test job must include actions/checkout."""
    with open(WORKFLOW_YML) as f:
        data = yaml.safe_load(f)
    steps = data["jobs"]["test"].get("steps", [])
    uses_values = [s.get("uses", "") for s in steps if "uses" in s]
    assert any("actions/checkout" in u for u in uses_values)


def test_workflow_yml_has_setup_python_step():
    """The test job must include actions/setup-python."""
    with open(WORKFLOW_YML) as f:
        data = yaml.safe_load(f)
    steps = data["jobs"]["test"].get("steps", [])
    uses_values = [s.get("uses", "") for s in steps if "uses" in s]
    assert any("actions/setup-python" in u for u in uses_values)


def test_workflow_yml_python_version_311():
    """The setup-python step must use Python 3.11."""
    with open(WORKFLOW_YML) as f:
        data = yaml.safe_load(f)
    steps = data["jobs"]["test"].get("steps", [])
    setup_python = next(
        (s for s in steps if "actions/setup-python" in s.get("uses", "")), None
    )
    assert setup_python is not None
    python_version = setup_python.get("with", {}).get("python-version", "")
    assert "3.11" in str(python_version)


def test_workflow_yml_installs_requirements():
    """The test job must install requirements.txt."""
    with open(WORKFLOW_YML) as f:
        data = yaml.safe_load(f)
    steps = data["jobs"]["test"].get("steps", [])
    run_commands = [s.get("run", "") for s in steps if "run" in s]
    assert any("requirements.txt" in cmd for cmd in run_commands)


def test_workflow_yml_runs_pytest():
    """The test job must run pytest."""
    with open(WORKFLOW_YML) as f:
        data = yaml.safe_load(f)
    steps = data["jobs"]["test"].get("steps", [])
    run_commands = [s.get("run", "") for s in steps if "run" in s]
    assert any("pytest" in cmd for cmd in run_commands)
