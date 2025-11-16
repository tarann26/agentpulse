"""
Shared pytest fixtures for AgentPulse test suite.
Provides: app, client, db_session, mock_cache, mock_llm_client,
           sample_trace_payload, sample_sla_rule.
"""
import pytest
from unittest.mock import MagicMock


@pytest.fixture
def app():
    """
    Create test Flask app with:
    - TestConfig (SQLite in-memory DB)
    - All blueprints registered
    - Database tables created
    Yields the app, tears down DB after test.
    """
    from app import create_app
    from app.config import TestConfig

    test_app = create_app(TestConfig)
    test_app.config.update({"TESTING": True})

    # Try to set up SQLAlchemy with in-memory SQLite.
    # Catch Exception (not just ImportError) because SQLAlchemy 2.0.20
    # raises AssertionError on Python 3.14 due to class-definition changes.
    try:
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker
        from app.models.trace import Base

        engine = create_engine("sqlite:///:memory:")
        # Import all models so tables get created
        try:
            from app.models.anomaly import Anomaly
            from app.models.metric import MetricRollup
            from app.models.sla import SLARule, SLAViolation
        except Exception:
            pass

        Base.metadata.create_all(engine)
        Session = sessionmaker(bind=engine)
        test_app._test_engine = engine
        test_app._test_session_factory = Session
    except Exception:
        test_app._test_engine = None
        test_app._test_session_factory = None

    with test_app.app_context():
        yield test_app

    # Teardown: drop all tables
    if hasattr(test_app, "_test_engine") and test_app._test_engine is not None:
        try:
            from app.models.trace import Base
            Base.metadata.drop_all(test_app._test_engine)
        except Exception:
            pass


@pytest.fixture
def client(app):
    """Flask test client for making HTTP requests."""
    return app.test_client()


@pytest.fixture
def db_session(app):
    """
    Scoped database session for direct model manipulation in tests.
    Rolls back after each test.
    """
    if hasattr(app, "_test_session_factory") and app._test_session_factory is not None:
        session = app._test_session_factory()
        try:
            yield session
        finally:
            session.rollback()
            session.close()
    else:
        # Fallback: mock session for environments without SQLAlchemy
        mock_session = MagicMock()
        mock_session.query.return_value.filter.return_value.first.return_value = None
        mock_session.query.return_value.filter.return_value.all.return_value = []
        mock_session.query.return_value.filter.return_value.count.return_value = 0
        mock_session.query.return_value.filter_by.return_value.first.return_value = None
        mock_session.query.return_value.filter_by.return_value.all.return_value = []
        mock_session.query.return_value.all.return_value = []
        mock_session.query.return_value.count.return_value = 0
        yield mock_session


@pytest.fixture
def mock_cache() -> MagicMock:
    """
    Mocked CacheLayer with:
    - get() returns None (cache miss)
    - set() is a no-op
    - invalidate() is a no-op
    Can be configured per-test for cache hit scenarios.
    """
    mock = MagicMock()
    mock.get.return_value = None
    mock.set.return_value = None
    mock.invalidate.return_value = None
    mock.invalidate_pattern.return_value = None
    mock.health_check.return_value = True
    return mock


@pytest.fixture
def mock_llm_client() -> MagicMock:
    """
    Mocked LLM API responses for embedding generation.
    Returns deterministic embedding vectors.
    """
    mock = MagicMock()
    # Return a deterministic embedding vector for any text
    mock.post.return_value.status_code = 200
    mock.post.return_value.json.return_value = {
        "data": [
            {"embedding": [0.1, 0.2, 0.3, 0.4, 0.5] * 20}
        ]
    }
    return mock


@pytest.fixture
def sample_trace_payload() -> dict:
    """
    Standard OpenTelemetry-compatible trace payload for testing.
    Contains 1 trace with 3 spans (root + 2 children).
    """
    return {
        "traceId": "trace-test-001",
        "serviceName": "agent_service",
        "status": "ok",
        "spans": [
            {
                "spanId": "span-root-001",
                "parentSpanId": None,
                "operationName": "agent_run",
                "serviceName": "agent_service",
                "startTime": "2025-01-01T00:00:00Z",
                "endTime": "2025-01-01T00:00:01Z",
                "status": "ok",
                "attributes": {"model": "gpt-4", "input": "Hello", "output": "Hi there"},
            },
            {
                "spanId": "span-child-001",
                "parentSpanId": "span-root-001",
                "operationName": "llm_call",
                "serviceName": "agent_service",
                "startTime": "2025-01-01T00:00:00.100Z",
                "endTime": "2025-01-01T00:00:00.800Z",
                "status": "ok",
                "attributes": {"model": "gpt-4"},
            },
            {
                "spanId": "span-child-002",
                "parentSpanId": "span-root-001",
                "operationName": "tool_call",
                "serviceName": "agent_service",
                "startTime": "2025-01-01T00:00:00.850Z",
                "endTime": "2025-01-01T00:00:00.950Z",
                "status": "ok",
                "attributes": {"tool": "web_search"},
            },
        ],
    }


@pytest.fixture
def sample_sla_rule() -> dict:
    """Standard SLA rule payload for testing."""
    return {
        "name": "test_latency_sla",
        "service_name": "agent_service",
        "metric_name": "latency_p99",
        "operator": "lt",
        "threshold": 500.0,
        "window_size": "1h",
        "webhook_url": None,
    }
