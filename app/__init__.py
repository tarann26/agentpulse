from typing import Optional, Type

from flask import Flask, jsonify
from sqlalchemy import create_engine
from sqlalchemy.orm import scoped_session, sessionmaker, Session


class _SQLAlchemyWrapper:
    """Minimal SQLAlchemy session manager (no Flask-SQLAlchemy dependency)."""

    def __init__(self):
        self.engine = None
        self._Session: Optional[scoped_session] = None

    def init_app(self, app: Flask) -> None:
        uri = app.config.get("SQLALCHEMY_DATABASE_URI", "sqlite:///:memory:")
        connect_args = {}
        if uri.startswith("sqlite"):
            connect_args["check_same_thread"] = False
        self.engine = create_engine(uri, connect_args=connect_args)
        session_factory = sessionmaker(bind=self.engine)
        self._Session = scoped_session(session_factory)

    def create_all(self, base) -> None:
        if self.engine is not None:
            base.metadata.create_all(self.engine)

    def session(self) -> Optional[scoped_session]:
        return self._Session


db = _SQLAlchemyWrapper()


def create_app(config_class=None) -> Flask:
    """
    Application factory.
    - Loads config from config_class (defaults to app.config.Config)
    - Initializes db (SQLAlchemy) with the app
    - Registers blueprints: traces_bp, metrics_bp, anomalies_bp, testgen_bp, slas_bp
    - Registers error handlers for 400, 404, 500
    - Returns configured Flask app
    """
    if config_class is None:
        from app.config import Config
        config_class = Config

    app = Flask(__name__)
    app.config.from_object(config_class)

    # Initialize SQLAlchemy
    db.init_app(app)

    # Create tables using the Base from models
    try:
        from app.models.trace import Base
        db.create_all(Base)
    except Exception:
        pass

    # Initialize cache singleton
    import app as app_module
    import app.cache as cache_module
    if cache_module.cache is None:
        from app.cache import CacheLayer
        try:
            cache_module.cache = CacheLayer(app.config.get("REDIS_URL", "redis://localhost:6379"))
        except Exception:
            pass

    # Register blueprints (conditional — other tasks may not be implemented yet)
    _register_blueprints(app)

    # Register error handlers
    @app.errorhandler(400)
    def bad_request(e):
        return jsonify({"error": "Bad Request", "message": str(e)}), 400

    @app.errorhandler(404)
    def not_found(e):
        return jsonify({"error": "Not Found", "message": str(e)}), 404

    @app.errorhandler(500)
    def internal_error(e):
        return jsonify({"error": "Internal Server Error", "message": str(e)}), 500

    return app


def _register_blueprints(app: Flask) -> None:
    """Register API blueprints, skipping any that are not yet implemented."""
    blueprints = [
        ("app.api.traces", "traces_bp"),
        ("app.api.metrics", "metrics_bp"),
        ("app.api.anomalies", "anomalies_bp"),
        ("app.api.testgen", "testgen_bp"),
        ("app.api.slas", "slas_bp"),
    ]
    for module_path, bp_name in blueprints:
        try:
            import importlib
            module = importlib.import_module(module_path)
            bp = getattr(module, bp_name)
            app.register_blueprint(bp)
        except (ImportError, AttributeError):
            pass


def get_db_session() -> Optional[Session]:
    """Return the current scoped database session."""
    if db._Session is None:
        return None
    return db._Session()
