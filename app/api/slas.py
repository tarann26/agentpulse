from flask import Blueprint, jsonify, request

from app.services.sla_engine import SLAEngine

slas_bp = Blueprint("slas", __name__, url_prefix="/api/slas")


class DuplicateRuleError(Exception):
    """Raised when a rule with the same name already exists."""


def _get_engine():
    """Instantiate SLAEngine with the current request's DB session."""
    try:
        from app import get_db_session
        session = get_db_session()
    except Exception:
        session = None
    return SLAEngine(session=session)


@slas_bp.route("", methods=["POST"])
def create_sla_rule():
    """
    POST /api/slas

    Create a new SLA rule.

    Request body:
    {
        "name": "agent_latency_sla",
        "service_name": "agent_service",
        "metric_name": "latency_p99",
        "operator": "lt",
        "threshold": 500.0,
        "window_size": "1h",
        "webhook_url": "https://hooks.example.com/alert"
    }

    Response 201: Created rule
    Response 400: Validation error
    Response 409: Rule name already exists
    """
    data = request.get_json(silent=True) or {}
    engine = _get_engine()

    try:
        rule = engine.create_rule(data)
    except DuplicateRuleError as exc:
        return jsonify({"error": str(exc)}), 409
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        # Catch IntegrityError (duplicate name) from SQLAlchemy
        error_str = str(exc).lower()
        if "unique" in error_str or "duplicate" in error_str or "integrity" in error_str:
            return jsonify({"error": "Rule with name already exists"}), 409
        return jsonify({"error": str(exc)}), 400

    return jsonify(rule), 201


@slas_bp.route("", methods=["GET"])
def list_sla_rules():
    """
    GET /api/slas?service=<name>&active=<bool>

    Response 200:
    {
        "rules": [...],
        "total": 5
    }
    """
    service_name = request.args.get("service")
    active_param = request.args.get("active", "true").lower()
    active_only = active_param in ("true", "1", "yes")

    engine = _get_engine()
    rules, total = engine.list_rules(service_name=service_name, active_only=active_only)

    return jsonify({"rules": rules, "total": total}), 200


@slas_bp.route("/<int:rule_id>", methods=["PUT"])
def update_sla_rule(rule_id: int):
    """
    PUT /api/slas/<rule_id>

    Update SLA rule fields.

    Response 200: Updated rule
    Response 404: {"error": "Rule not found"}
    """
    data = request.get_json(silent=True) or {}
    engine = _get_engine()

    updated = engine.update_rule(rule_id, data)
    if updated is None:
        return jsonify({"error": "Rule not found"}), 404

    return jsonify(updated), 200


@slas_bp.route("/<int:rule_id>", methods=["DELETE"])
def delete_sla_rule(rule_id: int):
    """
    DELETE /api/slas/<rule_id>

    Response 204: No content
    Response 404: {"error": "Rule not found"}
    """
    engine = _get_engine()

    deleted = engine.delete_rule(rule_id)
    if not deleted:
        return jsonify({"error": "Rule not found"}), 404

    return "", 204


@slas_bp.route("/violations", methods=["GET"])
def get_violations():
    """
    GET /api/slas/violations?service=<name>&rule_id=<id>&limit=<int>

    Response 200:
    {
        "violations": [...],
        "total": 12
    }
    """
    service_name = request.args.get("service")
    rule_id_param = request.args.get("rule_id")
    limit_param = request.args.get("limit", "50")

    rule_id = int(rule_id_param) if rule_id_param else None
    limit = int(limit_param)

    engine = _get_engine()
    violations, total = engine.get_violations(
        service_name=service_name, rule_id=rule_id, limit=limit
    )

    return jsonify({"violations": violations, "total": total}), 200
