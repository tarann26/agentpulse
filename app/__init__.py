from flask import Flask, jsonify


def create_app(config_class=None):
    app = Flask(__name__)

    if config_class is None:
        from app.config import Config
        config_class = Config

    app.config.from_object(config_class)

    # Register blueprints
    try:
        from app.api.traces import traces_bp
        app.register_blueprint(traces_bp)
    except ImportError:
        pass

    try:
        from app.api.metrics import metrics_bp
        app.register_blueprint(metrics_bp)
    except ImportError:
        pass

    try:
        from app.api.anomalies import anomalies_bp
        app.register_blueprint(anomalies_bp)
    except ImportError:
        pass

    try:
        from app.api.testgen import testgen_bp
        app.register_blueprint(testgen_bp)
    except ImportError:
        pass

    try:
        from app.api.slas import slas_bp
        app.register_blueprint(slas_bp)
    except ImportError:
        pass

    @app.errorhandler(400)
    def bad_request(e):
        return jsonify({"error": str(e)}), 400

    @app.errorhandler(404)
    def not_found(e):
        return jsonify({"error": str(e)}), 404

    @app.errorhandler(500)
    def internal_error(e):
        return jsonify({"error": str(e)}), 500

    return app


def get_db_session():
    """Return the current database session."""
    try:
        from flask import g
        return getattr(g, "db_session", None)
    except Exception:
        return None
