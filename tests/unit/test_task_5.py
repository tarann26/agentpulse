"""Unit tests for task-5: Aggregated metrics API and MetricsAggregator service."""
import json
import pytest
from unittest.mock import MagicMock, patch, call
from datetime import datetime


# ---------------------------------------------------------------------------
# MetricsAggregator tests
# ---------------------------------------------------------------------------

class TestMetricsAggregatorClassAttributes:
    def test_valid_windows_contains_required_values(self):
        from app.services.metrics_aggregator import MetricsAggregator
        assert set(MetricsAggregator.VALID_WINDOWS) == {"1m", "5m", "1h", "24h"}

    def test_cache_ttl_keys_match_valid_windows(self):
        from app.services.metrics_aggregator import MetricsAggregator
        assert set(MetricsAggregator.CACHE_TTL.keys()) == set(MetricsAggregator.VALID_WINDOWS)

    def test_cache_ttl_values_are_positive_ints(self):
        from app.services.metrics_aggregator import MetricsAggregator
        for window, ttl in MetricsAggregator.CACHE_TTL.items():
            assert isinstance(ttl, int), f"TTL for {window} should be int"
            assert ttl > 0, f"TTL for {window} should be positive"

    def test_cache_ttl_1m_is_30(self):
        from app.services.metrics_aggregator import MetricsAggregator
        assert MetricsAggregator.CACHE_TTL["1m"] == 30

    def test_cache_ttl_5m_is_60(self):
        from app.services.metrics_aggregator import MetricsAggregator
        assert MetricsAggregator.CACHE_TTL["5m"] == 60

    def test_cache_ttl_1h_is_300(self):
        from app.services.metrics_aggregator import MetricsAggregator
        assert MetricsAggregator.CACHE_TTL["1h"] == 300

    def test_cache_ttl_24h_is_900(self):
        from app.services.metrics_aggregator import MetricsAggregator
        assert MetricsAggregator.CACHE_TTL["24h"] == 900


class TestCacheKey:
    def setup_method(self):
        from app.services.metrics_aggregator import MetricsAggregator
        self.session = MagicMock()
        self.cache = MagicMock()
        self.agg = MetricsAggregator(self.session, self.cache)

    def test_cache_key_format(self):
        key = self.agg._cache_key("my_service", "1h")
        assert key == "metrics:my_service:1h"

    def test_cache_key_format_1m(self):
        key = self.agg._cache_key("agent_service", "1m")
        assert key == "metrics:agent_service:1m"

    def test_cache_key_format_24h(self):
        key = self.agg._cache_key("svc", "24h")
        assert key == "metrics:svc:24h"

    def test_cache_key_is_string(self):
        key = self.agg._cache_key("test", "5m")
        assert isinstance(key, str)

    def test_cache_key_contains_service_name(self):
        key = self.agg._cache_key("my_service", "1h")
        assert "my_service" in key

    def test_cache_key_contains_window(self):
        key = self.agg._cache_key("my_service", "1h")
        assert "1h" in key


class TestGetMetricsValidation:
    def setup_method(self):
        from app.services.metrics_aggregator import MetricsAggregator
        self.session = MagicMock()
        self.cache = MagicMock()
        self.cache.get.return_value = None
        self.agg = MetricsAggregator(self.session, self.cache)

    def test_invalid_window_raises_value_error(self):
        with pytest.raises(ValueError):
            self.agg.get_metrics("test_service", "2h")

    def test_invalid_window_bad_format_raises(self):
        with pytest.raises(ValueError):
            self.agg.get_metrics("test_service", "invalid")

    def test_invalid_window_empty_string_raises(self):
        with pytest.raises(ValueError):
            self.agg.get_metrics("test_service", "")

    def test_valid_window_1m_no_error(self):
        self.agg._query_materialized_view = MagicMock(return_value=None)
        # Should not raise ValueError
        result = self.agg.get_metrics("test_service", "1m")

    def test_valid_window_5m_no_error(self):
        self.agg._query_materialized_view = MagicMock(return_value=None)
        result = self.agg.get_metrics("test_service", "5m")

    def test_valid_window_1h_no_error(self):
        self.agg._query_materialized_view = MagicMock(return_value=None)
        result = self.agg.get_metrics("test_service", "1h")

    def test_valid_window_24h_no_error(self):
        self.agg._query_materialized_view = MagicMock(return_value=None)
        result = self.agg.get_metrics("test_service", "24h")


class TestGetMetricsCacheHit:
    def setup_method(self):
        from app.services.metrics_aggregator import MetricsAggregator
        self.session = MagicMock()
        self.cache = MagicMock()
        self.agg = MetricsAggregator(self.session, self.cache)
        self.cached_data = {
            "p50_latency_ms": 100.0,
            "p95_latency_ms": 200.0,
            "p99_latency_ms": 300.0,
            "error_rate": 0.01,
            "throughput": 5000,
        }
        self.cache.get.return_value = self.cached_data

    def test_cache_hit_returns_cached_data(self):
        result = self.agg.get_metrics("test_service", "1h")
        assert result == self.cached_data

    def test_cache_hit_checks_correct_key(self):
        self.agg.get_metrics("test_service", "1h")
        expected_key = "metrics:test_service:1h"
        self.cache.get.assert_called_once_with(expected_key)

    def test_cache_hit_does_not_call_db(self):
        self.agg._query_materialized_view = MagicMock()
        self.agg.get_metrics("test_service", "1h")
        self.agg._query_materialized_view.assert_not_called()

    def test_cache_hit_does_not_set_cache(self):
        self.agg.get_metrics("test_service", "1h")
        self.cache.set.assert_not_called()

    def test_cache_hit_returns_dict_with_latency_keys(self):
        result = self.agg.get_metrics("test_service", "1h")
        assert "p50_latency_ms" in result
        assert "p95_latency_ms" in result
        assert "p99_latency_ms" in result


class TestGetMetricsCacheMiss:
    def setup_method(self):
        from app.services.metrics_aggregator import MetricsAggregator
        self.session = MagicMock()
        self.cache = MagicMock()
        self.cache.get.return_value = None
        self.agg = MetricsAggregator(self.session, self.cache)
        self.db_data = {
            "p50_latency_ms": 120.5,
            "p95_latency_ms": 450.2,
            "p99_latency_ms": 890.1,
            "error_rate": 0.023,
            "throughput": 15234,
        }

    def test_cache_miss_queries_db(self):
        self.agg._query_materialized_view = MagicMock(return_value=self.db_data)
        self.agg.get_metrics("agent_service", "1h")
        self.agg._query_materialized_view.assert_called_once_with("agent_service", "1h")

    def test_cache_miss_returns_db_data(self):
        self.agg._query_materialized_view = MagicMock(return_value=self.db_data)
        result = self.agg.get_metrics("agent_service", "1h")
        assert result == self.db_data

    def test_cache_miss_stores_result_in_cache(self):
        self.agg._query_materialized_view = MagicMock(return_value=self.db_data)
        self.agg.get_metrics("agent_service", "1h")
        expected_key = "metrics:agent_service:1h"
        self.cache.set.assert_called_once_with(expected_key, self.db_data, 300)

    def test_cache_miss_uses_correct_ttl_for_1m(self):
        self.agg._query_materialized_view = MagicMock(return_value=self.db_data)
        self.agg.get_metrics("svc", "1m")
        self.cache.set.assert_called_once_with("metrics:svc:1m", self.db_data, 30)

    def test_cache_miss_uses_correct_ttl_for_5m(self):
        self.agg._query_materialized_view = MagicMock(return_value=self.db_data)
        self.agg.get_metrics("svc", "5m")
        self.cache.set.assert_called_once_with("metrics:svc:5m", self.db_data, 60)

    def test_cache_miss_uses_correct_ttl_for_24h(self):
        self.agg._query_materialized_view = MagicMock(return_value=self.db_data)
        self.agg.get_metrics("svc", "24h")
        self.cache.set.assert_called_once_with("metrics:svc:24h", self.db_data, 900)

    def test_cache_miss_no_db_data_returns_none(self):
        self.agg._query_materialized_view = MagicMock(return_value=None)
        result = self.agg.get_metrics("unknown_service", "1h")
        assert result is None

    def test_cache_miss_no_db_data_does_not_set_cache(self):
        self.agg._query_materialized_view = MagicMock(return_value=None)
        self.agg.get_metrics("unknown_service", "1h")
        self.cache.set.assert_not_called()


class TestRefreshViews:
    def setup_method(self):
        from app.services.metrics_aggregator import MetricsAggregator
        self.session = MagicMock()
        self.cache = MagicMock()
        self.agg = MetricsAggregator(self.session, self.cache)

    def test_refresh_views_returns_list(self):
        result = self.agg.refresh_views()
        assert isinstance(result, list)

    def test_refresh_views_returns_four_view_names(self):
        result = self.agg.refresh_views()
        assert len(result) == 4

    def test_refresh_views_includes_1m_view(self):
        result = self.agg.refresh_views()
        assert "mv_metrics_1m" in result

    def test_refresh_views_includes_5m_view(self):
        result = self.agg.refresh_views()
        assert "mv_metrics_5m" in result

    def test_refresh_views_includes_1h_view(self):
        result = self.agg.refresh_views()
        assert "mv_metrics_1h" in result

    def test_refresh_views_includes_24h_view(self):
        result = self.agg.refresh_views()
        assert "mv_metrics_24h" in result

    def test_refresh_views_executes_db_statements(self):
        self.agg.refresh_views()
        assert self.session.execute.call_count == 4

    def test_refresh_views_commits_session(self):
        self.agg.refresh_views()
        self.session.commit.assert_called()


class TestQueryMaterializedView:
    def setup_method(self):
        from app.services.metrics_aggregator import MetricsAggregator
        self.session = MagicMock()
        self.cache = MagicMock()
        self.agg = MetricsAggregator(self.session, self.cache)

    def test_query_maps_1h_window_to_correct_view(self):
        mock_row = MagicMock()
        mock_row.p50_latency_ms = 100.0
        mock_row.p95_latency_ms = 200.0
        mock_row.p99_latency_ms = 300.0
        mock_row.error_rate = 0.01
        mock_row.throughput = 5000
        self.session.execute.return_value.fetchone.return_value = mock_row

        result = self.agg._query_materialized_view("svc", "1h")
        # Verify execute was called
        assert self.session.execute.called
        # Verify the query text contains mv_metrics_1h
        call_args = str(self.session.execute.call_args)
        assert "mv_metrics_1h" in call_args

    def test_query_returns_dict_with_expected_keys(self):
        mock_row = MagicMock()
        mock_row.p50_latency_ms = 120.5
        mock_row.p95_latency_ms = 450.2
        mock_row.p99_latency_ms = 890.1
        mock_row.error_rate = 0.023
        mock_row.throughput = 15234
        self.session.execute.return_value.fetchone.return_value = mock_row

        result = self.agg._query_materialized_view("agent_service", "1h")
        assert result is not None
        assert "p50_latency_ms" in result
        assert "p95_latency_ms" in result
        assert "p99_latency_ms" in result
        assert "error_rate" in result
        assert "throughput" in result

    def test_query_returns_correct_values(self):
        mock_row = MagicMock()
        mock_row.p50_latency_ms = 120.5
        mock_row.p95_latency_ms = 450.2
        mock_row.p99_latency_ms = 890.1
        mock_row.error_rate = 0.023
        mock_row.throughput = 15234
        self.session.execute.return_value.fetchone.return_value = mock_row

        result = self.agg._query_materialized_view("agent_service", "1h")
        assert result["p50_latency_ms"] == 120.5
        assert result["p95_latency_ms"] == 450.2
        assert result["p99_latency_ms"] == 890.1
        assert result["error_rate"] == 0.023
        assert result["throughput"] == 15234

    def test_query_returns_none_when_no_row(self):
        self.session.execute.return_value.fetchone.return_value = None
        result = self.agg._query_materialized_view("unknown", "1h")
        assert result is None

    def test_query_maps_1m_window(self):
        self.session.execute.return_value.fetchone.return_value = None
        self.agg._query_materialized_view("svc", "1m")
        call_args = str(self.session.execute.call_args)
        assert "mv_metrics_1m" in call_args

    def test_query_maps_5m_window(self):
        self.session.execute.return_value.fetchone.return_value = None
        self.agg._query_materialized_view("svc", "5m")
        call_args = str(self.session.execute.call_args)
        assert "mv_metrics_5m" in call_args

    def test_query_maps_24h_window(self):
        self.session.execute.return_value.fetchone.return_value = None
        self.agg._query_materialized_view("svc", "24h")
        call_args = str(self.session.execute.call_args)
        assert "mv_metrics_24h" in call_args


# ---------------------------------------------------------------------------
# Flask API route tests
# ---------------------------------------------------------------------------

@pytest.fixture
def app():
    """Create a minimal Flask app that only registers metrics_bp for testing."""
    from flask import Flask
    from app.api.metrics import metrics_bp
    application = Flask(__name__)
    application.config["TESTING"] = True
    application.register_blueprint(metrics_bp)
    return application


@pytest.fixture
def client(app):
    return app.test_client()


class TestGetMetricsEndpoint:
    def test_missing_service_param_returns_400(self, client):
        response = client.get("/api/metrics")
        assert response.status_code == 400

    def test_missing_service_error_message(self, client):
        response = client.get("/api/metrics")
        data = json.loads(response.data)
        assert "error" in data
        assert "service" in data["error"].lower()

    def test_service_with_no_data_returns_404(self, client):
        with patch(
            "app.api.metrics.MetricsAggregator"
        ) as MockAgg:
            instance = MockAgg.return_value
            instance.get_metrics.return_value = None
            response = client.get("/api/metrics?service=nonexistent")
        assert response.status_code == 404

    def test_service_with_no_data_error_message(self, client):
        with patch("app.api.metrics.MetricsAggregator") as MockAgg:
            instance = MockAgg.return_value
            instance.get_metrics.return_value = None
            response = client.get("/api/metrics?service=nonexistent")
        data = json.loads(response.data)
        assert "error" in data

    def test_valid_service_returns_200(self, client):
        metrics_data = {
            "p50_latency_ms": 120.5,
            "p95_latency_ms": 450.2,
            "p99_latency_ms": 890.1,
            "error_rate": 0.023,
            "throughput": 15234,
        }
        with patch("app.api.metrics.MetricsAggregator") as MockAgg:
            instance = MockAgg.return_value
            instance.get_metrics.return_value = metrics_data
            response = client.get("/api/metrics?service=agent_service")
        assert response.status_code == 200

    def test_valid_service_response_has_service_field(self, client):
        metrics_data = {
            "p50_latency_ms": 120.5,
            "p95_latency_ms": 450.2,
            "p99_latency_ms": 890.1,
            "error_rate": 0.023,
            "throughput": 15234,
        }
        with patch("app.api.metrics.MetricsAggregator") as MockAgg:
            instance = MockAgg.return_value
            instance.get_metrics.return_value = metrics_data
            response = client.get("/api/metrics?service=agent_service")
        data = json.loads(response.data)
        assert data["service"] == "agent_service"

    def test_valid_service_response_has_window_field(self, client):
        metrics_data = {
            "p50_latency_ms": 120.5,
            "p95_latency_ms": 450.2,
            "p99_latency_ms": 890.1,
            "error_rate": 0.023,
            "throughput": 15234,
        }
        with patch("app.api.metrics.MetricsAggregator") as MockAgg:
            instance = MockAgg.return_value
            instance.get_metrics.return_value = metrics_data
            response = client.get("/api/metrics?service=agent_service&window=1h")
        data = json.loads(response.data)
        assert data["window"] == "1h"

    def test_default_window_is_1h(self, client):
        metrics_data = {
            "p50_latency_ms": 100.0,
            "p95_latency_ms": 200.0,
            "p99_latency_ms": 300.0,
            "error_rate": 0.01,
            "throughput": 1000,
        }
        with patch("app.api.metrics.MetricsAggregator") as MockAgg:
            instance = MockAgg.return_value
            instance.get_metrics.return_value = metrics_data
            response = client.get("/api/metrics?service=svc")
        data = json.loads(response.data)
        assert data["window"] == "1h"

    def test_response_has_metrics_field(self, client):
        metrics_data = {
            "p50_latency_ms": 120.5,
            "p95_latency_ms": 450.2,
            "p99_latency_ms": 890.1,
            "error_rate": 0.023,
            "throughput": 15234,
        }
        with patch("app.api.metrics.MetricsAggregator") as MockAgg:
            instance = MockAgg.return_value
            instance.get_metrics.return_value = metrics_data
            response = client.get("/api/metrics?service=agent_service")
        data = json.loads(response.data)
        assert "metrics" in data

    def test_response_metrics_has_latency_keys(self, client):
        metrics_data = {
            "p50_latency_ms": 120.5,
            "p95_latency_ms": 450.2,
            "p99_latency_ms": 890.1,
            "error_rate": 0.023,
            "throughput": 15234,
        }
        with patch("app.api.metrics.MetricsAggregator") as MockAgg:
            instance = MockAgg.return_value
            instance.get_metrics.return_value = metrics_data
            response = client.get("/api/metrics?service=agent_service")
        data = json.loads(response.data)
        assert "p50_latency_ms" in data["metrics"]
        assert "p95_latency_ms" in data["metrics"]
        assert "p99_latency_ms" in data["metrics"]

    def test_response_has_cached_field(self, client):
        metrics_data = {
            "p50_latency_ms": 120.5,
            "p95_latency_ms": 450.2,
            "p99_latency_ms": 890.1,
            "error_rate": 0.023,
            "throughput": 15234,
        }
        with patch("app.api.metrics.MetricsAggregator") as MockAgg:
            instance = MockAgg.return_value
            instance.get_metrics.return_value = metrics_data
            response = client.get("/api/metrics?service=agent_service")
        data = json.loads(response.data)
        assert "cached" in data

    def test_response_has_timestamp_field(self, client):
        metrics_data = {
            "p50_latency_ms": 120.5,
            "p95_latency_ms": 450.2,
            "p99_latency_ms": 890.1,
            "error_rate": 0.023,
            "throughput": 15234,
        }
        with patch("app.api.metrics.MetricsAggregator") as MockAgg:
            instance = MockAgg.return_value
            instance.get_metrics.return_value = metrics_data
            response = client.get("/api/metrics?service=agent_service")
        data = json.loads(response.data)
        assert "timestamp" in data

    def test_invalid_window_returns_400(self, client):
        with patch("app.api.metrics.MetricsAggregator") as MockAgg:
            instance = MockAgg.return_value
            instance.get_metrics.side_effect = ValueError("Invalid window")
            response = client.get("/api/metrics?service=svc&window=bad")
        assert response.status_code == 400

    def test_custom_window_passed_to_aggregator(self, client):
        metrics_data = {
            "p50_latency_ms": 100.0,
            "p95_latency_ms": 200.0,
            "p99_latency_ms": 300.0,
            "error_rate": 0.01,
            "throughput": 1000,
        }
        with patch("app.api.metrics.MetricsAggregator") as MockAgg:
            instance = MockAgg.return_value
            instance.get_metrics.return_value = metrics_data
            client.get("/api/metrics?service=svc&window=5m")
            instance.get_metrics.assert_called_once_with("svc", "5m")


class TestRefreshEndpoint:
    def test_refresh_returns_200(self, client):
        with patch("app.api.metrics.MetricsAggregator") as MockAgg:
            instance = MockAgg.return_value
            instance.refresh_views.return_value = [
                "mv_metrics_1m", "mv_metrics_5m", "mv_metrics_1h", "mv_metrics_24h"
            ]
            response = client.post("/api/metrics/refresh")
        assert response.status_code == 200

    def test_refresh_response_has_status(self, client):
        with patch("app.api.metrics.MetricsAggregator") as MockAgg:
            instance = MockAgg.return_value
            instance.refresh_views.return_value = [
                "mv_metrics_1m", "mv_metrics_5m", "mv_metrics_1h", "mv_metrics_24h"
            ]
            response = client.post("/api/metrics/refresh")
        data = json.loads(response.data)
        assert "status" in data
        assert data["status"] == "refreshed"

    def test_refresh_response_has_views(self, client):
        view_names = ["mv_metrics_1m", "mv_metrics_5m", "mv_metrics_1h", "mv_metrics_24h"]
        with patch("app.api.metrics.MetricsAggregator") as MockAgg:
            instance = MockAgg.return_value
            instance.refresh_views.return_value = view_names
            response = client.post("/api/metrics/refresh")
        data = json.loads(response.data)
        assert "views" in data
        assert data["views"] == view_names
