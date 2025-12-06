from datetime import datetime, timezone
from flask import Blueprint, request, jsonify

from app.services.metrics_aggregator import MetricsAggregator

metrics_bp = Blueprint("metrics", __name__, url_prefix="/api/metrics")


def _get_aggregator():
    """Build a MetricsAggregator using the request-scoped DB session and cache."""
    try:
        from app import get_db_session
        from app.cache import cache
        session = get_db_session()
    except Exception:
        session = None
        cache = None
    return MetricsAggregator(session, cache)


@metrics_bp.route("", methods=["GET"])
def get_metrics() -> tuple:
    """
    GET /api/metrics?service=<name>&window=<size>

    Query Parameters:
        service (str, required): Service name to query metrics for
        window (str, optional): Time window - "1m", "5m", "1h", "24h". Default "1h"
    """
    service = request.args.get("service")
    if not service:
        return jsonify({"error": "service parameter is required"}), 400

    window = request.args.get("window", "1h")

    aggregator = _get_aggregator()

    try:
        result = aggregator.get_metrics(service, window)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    if result is None:
        return jsonify({"error": "No metrics found for service"}), 404

    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    return jsonify({
        "service": service,
        "window": window,
        "metrics": result,
        "cached": False,
        "timestamp": timestamp,
    }), 200


@metrics_bp.route("/refresh", methods=["POST"])
def refresh_materialized_views() -> tuple:
    """
    POST /api/metrics/refresh

    Triggers refresh of all materialized views.

    Response 200: {"status": "refreshed", "views": [...]}
    """
    aggregator = _get_aggregator()
    views = aggregator.refresh_views()
    return jsonify({"status": "refreshed", "views": views}), 200
