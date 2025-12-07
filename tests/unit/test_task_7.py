"""
Unit tests for Task 7: SLA Rule Engine & Alerting

Tests verify:
- SLAEngine rule CRUD operations
- Threshold evaluation logic
- Violation deduplication
- Webhook dispatch with retry
- REST API endpoints
- Background worker
"""
import pytest
import json
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch, call


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_session():
    """Return a mock SQLAlchemy-like session."""
    session = MagicMock()
    return session


@pytest.fixture
def sla_engine(mock_session):
    from app.services.sla_engine import SLAEngine
    return SLAEngine(session=mock_session)


@pytest.fixture
def flask_app():
    from app.config import TestConfig
    from app import create_app
    app = create_app(config_class=TestConfig)
    app.config["TESTING"] = True
    return app


@pytest.fixture
def client(flask_app):
    return flask_app.test_client()


@pytest.fixture
def sample_rule_data():
    return {
        "name": "latency_sla",
        "service_name": "agent_service",
        "metric_name": "latency_p99",
        "operator": "lt",
        "threshold": 500.0,
        "window_size": "1h",
        "webhook_url": "https://hooks.example.com/alert",
    }


@pytest.fixture
def sample_rule_obj():
    """A mock SLARule database object."""
    rule = MagicMock()
    rule.id = 1
    rule.name = "latency_sla"
    rule.service_name = "agent_service"
    rule.metric_name = "latency_p99"
    rule.operator = "lt"
    rule.threshold = 500.0
    rule.window_size = "1h"
    rule.webhook_url = "https://hooks.example.com/alert"
    rule.is_active = True
    rule.created_at = datetime(2025, 12, 1, 0, 0, 0)
    return rule


@pytest.fixture
def sample_violation_obj(sample_rule_obj):
    """A mock SLAViolation database object."""
    v = MagicMock()
    v.id = 1
    v.rule_id = 1
    v.rule = sample_rule_obj
    v.observed_value = 650.0
    v.threshold = 500.0
    v.window_start = datetime(2025, 12, 1, 10, 0, 0)
    v.window_end = datetime(2025, 12, 1, 11, 0, 0)
    v.webhook_dispatched = True
    v.webhook_response_code = 200
    v.deduplicated = False
    v.detected_at = datetime(2025, 12, 1, 11, 5, 0)
    return v


# ---------------------------------------------------------------------------
# SLAEngine constants
# ---------------------------------------------------------------------------

class TestSLAEngineConstants:
    def test_valid_operators(self):
        from app.services.sla_engine import SLAEngine
        assert "lt" in SLAEngine.VALID_OPERATORS
        assert "gt" in SLAEngine.VALID_OPERATORS
        assert "lte" in SLAEngine.VALID_OPERATORS
        assert "gte" in SLAEngine.VALID_OPERATORS
        assert len(SLAEngine.VALID_OPERATORS) == 4

    def test_valid_metrics(self):
        from app.services.sla_engine import SLAEngine
        assert "latency_p50" in SLAEngine.VALID_METRICS
        assert "latency_p95" in SLAEngine.VALID_METRICS
        assert "latency_p99" in SLAEngine.VALID_METRICS
        assert "error_rate" in SLAEngine.VALID_METRICS
        assert "throughput" in SLAEngine.VALID_METRICS

    def test_max_webhook_retries(self):
        from app.services.sla_engine import SLAEngine
        assert SLAEngine.MAX_WEBHOOK_RETRIES == 3

    def test_webhook_timeout(self):
        from app.services.sla_engine import SLAEngine
        assert SLAEngine.WEBHOOK_TIMEOUT == 10


# ---------------------------------------------------------------------------
# _check_threshold
# ---------------------------------------------------------------------------

class TestCheckThreshold:
    def test_lt_violated_when_value_exceeds_threshold(self, sla_engine):
        # SLA: latency should be < 500. Value=600 -> VIOLATED
        assert sla_engine._check_threshold(600.0, "lt", 500.0) is True

    def test_lt_not_violated_when_value_below_threshold(self, sla_engine):
        # SLA: latency should be < 500. Value=400 -> OK
        assert sla_engine._check_threshold(400.0, "lt", 500.0) is False

    def test_lt_not_violated_when_value_equals_threshold(self, sla_engine):
        # SLA: latency should be < 500. Value=500 -> VIOLATED (not strictly less)
        assert sla_engine._check_threshold(500.0, "lt", 500.0) is True

    def test_gt_violated_when_value_below_threshold(self, sla_engine):
        # SLA: throughput should be > 100. Value=50 -> VIOLATED
        assert sla_engine._check_threshold(50.0, "gt", 100.0) is True

    def test_gt_not_violated_when_value_exceeds_threshold(self, sla_engine):
        # SLA: throughput should be > 100. Value=200 -> OK
        assert sla_engine._check_threshold(200.0, "gt", 100.0) is False

    def test_lte_violated_when_value_exceeds_threshold(self, sla_engine):
        # SLA: latency should be <= 500. Value=501 -> VIOLATED
        assert sla_engine._check_threshold(501.0, "lte", 500.0) is True

    def test_lte_not_violated_when_value_equals_threshold(self, sla_engine):
        # SLA: latency should be <= 500. Value=500 -> OK
        assert sla_engine._check_threshold(500.0, "lte", 500.0) is False

    def test_gte_violated_when_value_below_threshold(self, sla_engine):
        # SLA: throughput should be >= 100. Value=99 -> VIOLATED
        assert sla_engine._check_threshold(99.0, "gte", 100.0) is True

    def test_gte_not_violated_when_value_equals_threshold(self, sla_engine):
        # SLA: throughput should be >= 100. Value=100 -> OK
        assert sla_engine._check_threshold(100.0, "gte", 100.0) is False

    def test_invalid_operator_raises_value_error(self, sla_engine):
        with pytest.raises((ValueError, KeyError)):
            sla_engine._check_threshold(100.0, "invalid_op", 200.0)


# ---------------------------------------------------------------------------
# create_rule
# ---------------------------------------------------------------------------

class TestCreateRule:
    def test_create_rule_returns_dict_with_required_fields(
        self, sla_engine, mock_session, sample_rule_data, sample_rule_obj
    ):
        mock_session.add.return_value = None
        mock_session.commit.return_value = None
        mock_session.refresh.side_effect = lambda r: setattr(r, "id", 1)

        # Patch the model class to return our mock
        with patch("app.services.sla_engine.SLARule") as MockSLARule:
            instance = sample_rule_obj
            MockSLARule.return_value = instance
            result = sla_engine.create_rule(sample_rule_data)

        assert isinstance(result, dict)
        assert "id" in result
        assert result["name"] == "latency_sla"
        assert result["service_name"] == "agent_service"
        assert result["threshold"] == 500.0
        assert result["operator"] == "lt"

    def test_create_rule_missing_required_field_raises_value_error(self, sla_engine):
        incomplete = {"name": "test_sla"}
        with pytest.raises(ValueError):
            sla_engine.create_rule(incomplete)

    def test_create_rule_invalid_operator_raises_value_error(
        self, sla_engine, sample_rule_data
    ):
        sample_rule_data["operator"] = "invalid"
        with pytest.raises(ValueError):
            sla_engine.create_rule(sample_rule_data)

    def test_create_rule_invalid_metric_raises_value_error(
        self, sla_engine, sample_rule_data
    ):
        sample_rule_data["metric_name"] = "unknown_metric"
        with pytest.raises(ValueError):
            sla_engine.create_rule(sample_rule_data)

    def test_create_rule_calls_session_add_and_commit(
        self, sla_engine, mock_session, sample_rule_data, sample_rule_obj
    ):
        with patch("app.services.sla_engine.SLARule") as MockSLARule:
            MockSLARule.return_value = sample_rule_obj
            sla_engine.create_rule(sample_rule_data)

        mock_session.add.assert_called_once()
        mock_session.commit.assert_called_once()


# ---------------------------------------------------------------------------
# list_rules
# ---------------------------------------------------------------------------

class TestListRules:
    def test_list_rules_returns_tuple_of_list_and_count(
        self, sla_engine, mock_session, sample_rule_obj
    ):
        mock_query = MagicMock()
        mock_session.query.return_value = mock_query
        mock_query.filter.return_value = mock_query
        mock_query.all.return_value = [sample_rule_obj]
        mock_query.count.return_value = 1

        with patch("app.services.sla_engine.SLARule"):
            rules, total = sla_engine.list_rules()

        assert isinstance(rules, list)
        assert isinstance(total, int)
        assert total == 1
        assert len(rules) == 1

    def test_list_rules_active_only_filters_inactive(
        self, sla_engine, mock_session, sample_rule_obj
    ):
        mock_query = MagicMock()
        mock_session.query.return_value = mock_query
        mock_query.filter.return_value = mock_query
        mock_query.all.return_value = [sample_rule_obj]
        mock_query.count.return_value = 1

        with patch("app.services.sla_engine.SLARule"):
            rules, total = sla_engine.list_rules(active_only=True)

        # filter should be called at least once (for is_active=True)
        mock_query.filter.assert_called()

    def test_list_rules_by_service_name(
        self, sla_engine, mock_session, sample_rule_obj
    ):
        mock_query = MagicMock()
        mock_session.query.return_value = mock_query
        mock_query.filter.return_value = mock_query
        mock_query.all.return_value = [sample_rule_obj]
        mock_query.count.return_value = 1

        with patch("app.services.sla_engine.SLARule"):
            rules, total = sla_engine.list_rules(service_name="agent_service")

        mock_query.filter.assert_called()


# ---------------------------------------------------------------------------
# update_rule
# ---------------------------------------------------------------------------

class TestUpdateRule:
    def test_update_rule_returns_updated_dict(
        self, sla_engine, mock_session, sample_rule_obj
    ):
        mock_session.get.return_value = sample_rule_obj
        mock_session.commit.return_value = None

        with patch("app.services.sla_engine.SLARule"):
            result = sla_engine.update_rule(1, {"threshold": 600.0})

        assert result is not None
        assert isinstance(result, dict)

    def test_update_rule_not_found_returns_none(self, sla_engine, mock_session):
        mock_session.get.return_value = None

        with patch("app.services.sla_engine.SLARule"):
            result = sla_engine.update_rule(999, {"threshold": 600.0})

        assert result is None

    def test_update_rule_applies_changes(
        self, sla_engine, mock_session, sample_rule_obj
    ):
        mock_session.get.return_value = sample_rule_obj

        with patch("app.services.sla_engine.SLARule"):
            sla_engine.update_rule(1, {"threshold": 750.0, "is_active": False})

        assert sample_rule_obj.threshold == 750.0
        assert sample_rule_obj.is_active is False
        mock_session.commit.assert_called_once()


# ---------------------------------------------------------------------------
# delete_rule
# ---------------------------------------------------------------------------

class TestDeleteRule:
    def test_delete_rule_returns_true_when_found(
        self, sla_engine, mock_session, sample_rule_obj
    ):
        mock_session.get.return_value = sample_rule_obj

        with patch("app.services.sla_engine.SLARule"):
            result = sla_engine.delete_rule(1)

        assert result is True
        mock_session.delete.assert_called_once_with(sample_rule_obj)
        mock_session.commit.assert_called_once()

    def test_delete_rule_returns_false_when_not_found(self, sla_engine, mock_session):
        mock_session.get.return_value = None

        with patch("app.services.sla_engine.SLARule"):
            result = sla_engine.delete_rule(999)

        assert result is False
        mock_session.delete.assert_not_called()


# ---------------------------------------------------------------------------
# _deduplicate_violation
# ---------------------------------------------------------------------------

class TestDeduplicateViolation:
    def test_returns_true_when_duplicate_exists(self, sla_engine, mock_session):
        # Existing violation found in same window -> should be deduplicated
        mock_query = MagicMock()
        mock_session.query.return_value = mock_query
        mock_query.filter.return_value = mock_query
        mock_query.first.return_value = MagicMock()  # something found

        with patch("app.services.sla_engine.SLAViolation"):
            window_start = datetime(2025, 12, 1, 10, 0, 0)
            result = sla_engine._deduplicate_violation(1, window_start)

        assert result is True

    def test_returns_false_when_no_duplicate(self, sla_engine, mock_session):
        mock_query = MagicMock()
        mock_session.query.return_value = mock_query
        mock_query.filter.return_value = mock_query
        mock_query.first.return_value = None  # nothing found

        with patch("app.services.sla_engine.SLAViolation"):
            window_start = datetime(2025, 12, 1, 10, 0, 0)
            result = sla_engine._deduplicate_violation(1, window_start)

        assert result is False


# ---------------------------------------------------------------------------
# _dispatch_webhook
# ---------------------------------------------------------------------------

class TestDispatchWebhook:
    def test_successful_dispatch_returns_status_code(self, sla_engine):
        mock_response = MagicMock()
        mock_response.status_code = 200

        with patch("requests.post", return_value=mock_response):
            result = sla_engine._dispatch_webhook(
                "https://hooks.example.com/alert",
                {"rule": "latency_sla", "value": 650.0},
            )

        assert result == 200

    def test_returns_none_when_all_retries_fail(self, sla_engine):
        with patch("requests.post", side_effect=Exception("connection error")):
            result = sla_engine._dispatch_webhook(
                "https://hooks.example.com/alert",
                {"rule": "latency_sla", "value": 650.0},
            )

        assert result is None

    def test_retries_up_to_max_retries(self, sla_engine):
        with patch("requests.post", side_effect=Exception("connection error")) as mock_post:
            sla_engine._dispatch_webhook(
                "https://hooks.example.com/alert",
                {"rule": "latency_sla"},
            )

        assert mock_post.call_count == sla_engine.MAX_WEBHOOK_RETRIES

    def test_returns_status_code_on_retry_success(self, sla_engine):
        mock_response = MagicMock()
        mock_response.status_code = 200

        with patch(
            "requests.post",
            side_effect=[Exception("fail"), Exception("fail"), mock_response],
        ):
            result = sla_engine._dispatch_webhook(
                "https://hooks.example.com/alert", {"rule": "latency_sla"}
            )

        assert result == 200


# ---------------------------------------------------------------------------
# evaluate_rules
# ---------------------------------------------------------------------------

class TestEvaluateRules:
    def test_returns_list_of_violations(self, sla_engine, mock_session, sample_rule_obj):
        # Setup: one active rule with a metric that violates threshold
        mock_rules_query = MagicMock()
        mock_session.query.return_value = mock_rules_query
        mock_rules_query.filter.return_value = mock_rules_query

        metric = MagicMock()
        metric.p99_latency_ms = 650.0  # exceeds threshold of 500
        metric.window_start = datetime(2025, 12, 1, 10, 0, 0)
        metric.window_end = datetime(2025, 12, 1, 11, 0, 0)

        # first call returns rules, second returns metrics
        mock_rules_query.all.return_value = [sample_rule_obj]
        mock_rules_query.order_by.return_value = mock_rules_query
        mock_rules_query.first.return_value = metric

        with patch("app.services.sla_engine.SLARule"), \
             patch("app.services.sla_engine.SLAViolation") as MockViolation, \
             patch("app.services.sla_engine.MetricRollup"):

            # Stub the dedup check (no duplicate)
            sla_engine._deduplicate_violation = MagicMock(return_value=False)
            # Stub webhook (success)
            sla_engine._dispatch_webhook = MagicMock(return_value=200)

            violation_instance = MagicMock()
            violation_instance.id = 1
            violation_instance.rule_id = 1
            violation_instance.rule = sample_rule_obj
            violation_instance.observed_value = 650.0
            violation_instance.threshold = 500.0
            violation_instance.window_start = datetime(2025, 12, 1, 10, 0, 0)
            violation_instance.window_end = datetime(2025, 12, 1, 11, 0, 0)
            violation_instance.webhook_dispatched = True
            violation_instance.webhook_response_code = 200
            violation_instance.deduplicated = False
            violation_instance.detected_at = datetime(2025, 12, 1, 11, 0, 0)
            MockViolation.return_value = violation_instance

            result = sla_engine.evaluate_rules()

        assert isinstance(result, list)

    def test_skips_duplicate_violations(self, sla_engine, mock_session, sample_rule_obj):
        mock_query = MagicMock()
        mock_session.query.return_value = mock_query
        mock_query.filter.return_value = mock_query
        mock_query.all.return_value = [sample_rule_obj]
        mock_query.order_by.return_value = mock_query

        metric = MagicMock()
        metric.p99_latency_ms = 650.0
        metric.window_start = datetime(2025, 12, 1, 10, 0, 0)
        metric.window_end = datetime(2025, 12, 1, 11, 0, 0)
        mock_query.first.return_value = metric

        with patch("app.services.sla_engine.SLARule"), \
             patch("app.services.sla_engine.SLAViolation"), \
             patch("app.services.sla_engine.MetricRollup"):

            sla_engine._deduplicate_violation = MagicMock(return_value=True)
            sla_engine._dispatch_webhook = MagicMock(return_value=200)

            result = sla_engine.evaluate_rules()

        # Duplicate detected, so no new violations should be added
        assert isinstance(result, list)
        assert len(result) == 0

    def test_no_violations_when_threshold_not_breached(
        self, sla_engine, mock_session, sample_rule_obj
    ):
        mock_query = MagicMock()
        mock_session.query.return_value = mock_query
        mock_query.filter.return_value = mock_query
        mock_query.all.return_value = [sample_rule_obj]
        mock_query.order_by.return_value = mock_query

        metric = MagicMock()
        metric.p99_latency_ms = 300.0  # below threshold of 500
        metric.window_start = datetime(2025, 12, 1, 10, 0, 0)
        metric.window_end = datetime(2025, 12, 1, 11, 0, 0)
        mock_query.first.return_value = metric

        with patch("app.services.sla_engine.SLARule"), \
             patch("app.services.sla_engine.SLAViolation"), \
             patch("app.services.sla_engine.MetricRollup"):

            sla_engine._deduplicate_violation = MagicMock(return_value=False)

            result = sla_engine.evaluate_rules()

        assert result == []


# ---------------------------------------------------------------------------
# get_violations
# ---------------------------------------------------------------------------

class TestGetViolations:
    def test_returns_tuple_of_list_and_count(
        self, sla_engine, mock_session, sample_violation_obj
    ):
        mock_query = MagicMock()
        mock_session.query.return_value = mock_query
        mock_query.join.return_value = mock_query
        mock_query.filter.return_value = mock_query
        mock_query.limit.return_value = mock_query
        mock_query.all.return_value = [sample_violation_obj]
        mock_query.count.return_value = 1

        with patch("app.services.sla_engine.SLAViolation"), \
             patch("app.services.sla_engine.SLARule"):
            violations, total = sla_engine.get_violations()

        assert isinstance(violations, list)
        assert isinstance(total, int)
        assert total == 1

    def test_filters_by_rule_id(
        self, sla_engine, mock_session, sample_violation_obj
    ):
        mock_query = MagicMock()
        mock_session.query.return_value = mock_query
        mock_query.join.return_value = mock_query
        mock_query.filter.return_value = mock_query
        mock_query.limit.return_value = mock_query
        mock_query.all.return_value = [sample_violation_obj]
        mock_query.count.return_value = 1

        with patch("app.services.sla_engine.SLAViolation"), \
             patch("app.services.sla_engine.SLARule"):
            violations, total = sla_engine.get_violations(rule_id=1)

        mock_query.filter.assert_called()

    def test_violation_dict_has_expected_fields(
        self, sla_engine, mock_session, sample_violation_obj
    ):
        mock_query = MagicMock()
        mock_session.query.return_value = mock_query
        mock_query.join.return_value = mock_query
        mock_query.filter.return_value = mock_query
        mock_query.limit.return_value = mock_query
        mock_query.all.return_value = [sample_violation_obj]
        mock_query.count.return_value = 1

        with patch("app.services.sla_engine.SLAViolation"), \
             patch("app.services.sla_engine.SLARule"):
            violations, total = sla_engine.get_violations()

        assert len(violations) == 1
        v = violations[0]
        assert "id" in v
        assert "rule_id" in v
        assert "observed_value" in v
        assert "threshold" in v
        assert "webhook_dispatched" in v


# ---------------------------------------------------------------------------
# REST API: POST /api/slas
# ---------------------------------------------------------------------------

class TestCreateSLARuleAPI:
    def test_create_rule_returns_201(self, client, sample_rule_data):
        with patch("app.api.slas.SLAEngine") as MockEngine:
            engine_instance = MockEngine.return_value
            engine_instance.create_rule.return_value = {
                "id": 1,
                "name": "latency_sla",
                "service_name": "agent_service",
                "metric_name": "latency_p99",
                "operator": "lt",
                "threshold": 500.0,
                "window_size": "1h",
                "webhook_url": "https://hooks.example.com/alert",
                "is_active": True,
                "created_at": "2025-12-01T00:00:00",
            }

            resp = client.post(
                "/api/slas",
                json=sample_rule_data,
                content_type="application/json",
            )

        assert resp.status_code == 201
        data = resp.get_json()
        assert data["id"] == 1
        assert data["name"] == "latency_sla"

    def test_create_rule_returns_400_on_validation_error(self, client):
        with patch("app.api.slas.SLAEngine") as MockEngine:
            engine_instance = MockEngine.return_value
            engine_instance.create_rule.side_effect = ValueError("Missing field")

            resp = client.post(
                "/api/slas",
                json={"name": "bad_rule"},
                content_type="application/json",
            )

        assert resp.status_code == 400
        data = resp.get_json()
        assert "error" in data

    def test_create_rule_returns_409_on_duplicate_name(self, client, sample_rule_data):
        with patch("app.api.slas.SLAEngine") as MockEngine:
            from app.api.slas import DuplicateRuleError
            engine_instance = MockEngine.return_value
            engine_instance.create_rule.side_effect = DuplicateRuleError("Rule already exists")

            resp = client.post(
                "/api/slas",
                json=sample_rule_data,
                content_type="application/json",
            )

        assert resp.status_code == 409
        data = resp.get_json()
        assert "error" in data


# ---------------------------------------------------------------------------
# REST API: GET /api/slas
# ---------------------------------------------------------------------------

class TestListSLARulesAPI:
    def test_list_rules_returns_200(self, client):
        with patch("app.api.slas.SLAEngine") as MockEngine:
            engine_instance = MockEngine.return_value
            engine_instance.list_rules.return_value = (
                [
                    {
                        "id": 1,
                        "name": "latency_sla",
                        "service_name": "agent_service",
                        "is_active": True,
                    }
                ],
                1,
            )

            resp = client.get("/api/slas")

        assert resp.status_code == 200
        data = resp.get_json()
        assert "rules" in data
        assert "total" in data
        assert data["total"] == 1


# ---------------------------------------------------------------------------
# REST API: PUT /api/slas/<rule_id>
# ---------------------------------------------------------------------------

class TestUpdateSLARuleAPI:
    def test_update_rule_returns_200(self, client):
        with patch("app.api.slas.SLAEngine") as MockEngine:
            engine_instance = MockEngine.return_value
            engine_instance.update_rule.return_value = {
                "id": 1,
                "name": "latency_sla",
                "threshold": 750.0,
                "is_active": True,
            }

            resp = client.put(
                "/api/slas/1",
                json={"threshold": 750.0},
                content_type="application/json",
            )

        assert resp.status_code == 200
        data = resp.get_json()
        assert data["threshold"] == 750.0

    def test_update_rule_returns_404_when_not_found(self, client):
        with patch("app.api.slas.SLAEngine") as MockEngine:
            engine_instance = MockEngine.return_value
            engine_instance.update_rule.return_value = None

            resp = client.put(
                "/api/slas/999",
                json={"threshold": 750.0},
                content_type="application/json",
            )

        assert resp.status_code == 404
        data = resp.get_json()
        assert "error" in data


# ---------------------------------------------------------------------------
# REST API: DELETE /api/slas/<rule_id>
# ---------------------------------------------------------------------------

class TestDeleteSLARuleAPI:
    def test_delete_rule_returns_204(self, client):
        with patch("app.api.slas.SLAEngine") as MockEngine:
            engine_instance = MockEngine.return_value
            engine_instance.delete_rule.return_value = True

            resp = client.delete("/api/slas/1")

        assert resp.status_code == 204

    def test_delete_rule_returns_404_when_not_found(self, client):
        with patch("app.api.slas.SLAEngine") as MockEngine:
            engine_instance = MockEngine.return_value
            engine_instance.delete_rule.return_value = False

            resp = client.delete("/api/slas/999")

        assert resp.status_code == 404
        data = resp.get_json()
        assert "error" in data


# ---------------------------------------------------------------------------
# REST API: GET /api/slas/violations
# ---------------------------------------------------------------------------

class TestGetViolationsAPI:
    def test_get_violations_returns_200(self, client):
        with patch("app.api.slas.SLAEngine") as MockEngine:
            engine_instance = MockEngine.return_value
            engine_instance.get_violations.return_value = (
                [
                    {
                        "id": 1,
                        "rule_id": 1,
                        "rule_name": "latency_sla",
                        "observed_value": 650.0,
                        "threshold": 500.0,
                        "window_start": "2025-12-01T10:00:00",
                        "window_end": "2025-12-01T11:00:00",
                        "webhook_dispatched": True,
                        "detected_at": "2025-12-01T11:05:00",
                    }
                ],
                1,
            )

            resp = client.get("/api/slas/violations")

        assert resp.status_code == 200
        data = resp.get_json()
        assert "violations" in data
        assert "total" in data
        assert data["total"] == 1


# ---------------------------------------------------------------------------
# SLA Worker
# ---------------------------------------------------------------------------

class TestSLAWorker:
    def test_run_sla_worker_calls_evaluate_rules(self):
        from app.workers.sla_worker import run_sla_worker

        with patch("app.workers.sla_worker.create_app") as mock_create_app, \
             patch("app.workers.sla_worker.SLAEngine") as MockEngine, \
             patch("time.sleep", side_effect=StopIteration):

            mock_app = MagicMock()
            mock_app.app_context.return_value.__enter__ = MagicMock(return_value=None)
            mock_app.app_context.return_value.__exit__ = MagicMock(return_value=False)
            mock_create_app.return_value = mock_app

            engine_instance = MockEngine.return_value
            engine_instance.evaluate_rules.return_value = []

            with pytest.raises(StopIteration):
                run_sla_worker(poll_interval=1)

        engine_instance.evaluate_rules.assert_called_once()

    def test_run_sla_worker_sleeps_for_poll_interval(self):
        from app.workers.sla_worker import run_sla_worker

        sleep_calls = []

        def fake_sleep(n):
            sleep_calls.append(n)
            raise StopIteration

        with patch("app.workers.sla_worker.create_app") as mock_create_app, \
             patch("app.workers.sla_worker.SLAEngine") as MockEngine, \
             patch("time.sleep", side_effect=fake_sleep):

            mock_app = MagicMock()
            mock_app.app_context.return_value.__enter__ = MagicMock(return_value=None)
            mock_app.app_context.return_value.__exit__ = MagicMock(return_value=False)
            mock_create_app.return_value = mock_app
            MockEngine.return_value.evaluate_rules.return_value = []

            with pytest.raises(StopIteration):
                run_sla_worker(poll_interval=30)

        assert sleep_calls == [30]
