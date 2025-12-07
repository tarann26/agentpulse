import time
import logging
from datetime import datetime
from typing import Optional

import requests

from app.models.sla import SLARule, SLAViolation
from app.models.metric import MetricRollup

logger = logging.getLogger(__name__)

# Maps metric_name to MetricRollup attribute name
_METRIC_ATTR_MAP = {
    "latency_p50": "p50_latency_ms",
    "latency_p95": "p95_latency_ms",
    "latency_p99": "p99_latency_ms",
    "error_rate": "error_rate",
    "throughput": "throughput",
}

_REQUIRED_FIELDS = {"name", "service_name", "metric_name", "operator", "threshold", "window_size"}


def _rule_to_dict(rule) -> dict:
    return {
        "id": rule.id,
        "name": rule.name,
        "service_name": rule.service_name,
        "metric_name": rule.metric_name,
        "operator": rule.operator,
        "threshold": rule.threshold,
        "window_size": rule.window_size,
        "webhook_url": rule.webhook_url,
        "is_active": rule.is_active,
        "created_at": rule.created_at.isoformat() if isinstance(rule.created_at, datetime) else str(rule.created_at),
    }


def _violation_to_dict(v) -> dict:
    rule_name = v.rule.name if v.rule else None
    return {
        "id": v.id,
        "rule_id": v.rule_id,
        "rule_name": rule_name,
        "observed_value": v.observed_value,
        "threshold": v.threshold,
        "window_start": v.window_start.isoformat() if isinstance(v.window_start, datetime) else str(v.window_start),
        "window_end": v.window_end.isoformat() if isinstance(v.window_end, datetime) else str(v.window_end),
        "webhook_dispatched": v.webhook_dispatched,
        "webhook_response_code": v.webhook_response_code,
        "deduplicated": v.deduplicated,
        "detected_at": v.detected_at.isoformat() if isinstance(v.detected_at, datetime) else str(v.detected_at),
    }


class SLAEngine:
    VALID_OPERATORS: list = ["lt", "gt", "lte", "gte"]
    VALID_METRICS: list = [
        "latency_p50",
        "latency_p95",
        "latency_p99",
        "error_rate",
        "throughput",
    ]
    MAX_WEBHOOK_RETRIES: int = 3
    WEBHOOK_TIMEOUT: int = 10  # seconds

    def __init__(self, session) -> None:
        self.session = session

    # ------------------------------------------------------------------
    # Rule CRUD
    # ------------------------------------------------------------------

    def create_rule(self, rule_data: dict) -> dict:
        """
        Create a new SLA rule.

        Raises:
            ValueError: If rule_data is invalid (missing fields or invalid operator/metric)
        """
        missing = _REQUIRED_FIELDS - set(rule_data.keys())
        if missing:
            raise ValueError(f"Missing required fields: {missing}")

        operator = rule_data["operator"]
        if operator not in self.VALID_OPERATORS:
            raise ValueError(
                f"Invalid operator '{operator}'. Must be one of {self.VALID_OPERATORS}"
            )

        metric_name = rule_data["metric_name"]
        if metric_name not in self.VALID_METRICS:
            raise ValueError(
                f"Invalid metric_name '{metric_name}'. Must be one of {self.VALID_METRICS}"
            )

        rule = SLARule(
            name=rule_data["name"],
            service_name=rule_data["service_name"],
            metric_name=metric_name,
            operator=operator,
            threshold=float(rule_data["threshold"]),
            window_size=rule_data["window_size"],
            webhook_url=rule_data.get("webhook_url"),
            is_active=rule_data.get("is_active", True),
        )

        self.session.add(rule)
        self.session.commit()

        try:
            self.session.refresh(rule)
        except Exception:
            pass

        return _rule_to_dict(rule)

    def list_rules(
        self, service_name: Optional[str] = None, active_only: bool = True
    ) -> tuple:
        """List SLA rules with optional filtering. Returns (rules, total_count)."""
        query = self.session.query(SLARule)

        if active_only:
            query = query.filter(SLARule.is_active == True)  # noqa: E712

        if service_name is not None:
            query = query.filter(SLARule.service_name == service_name)

        rules = query.all()
        total = query.count()

        return [_rule_to_dict(r) for r in rules], total

    def update_rule(self, rule_id: int, updates: dict) -> Optional[dict]:
        """
        Update an existing SLA rule.
        Returns updated rule dict, or None if not found.
        """
        rule = self.session.get(SLARule, rule_id)
        if rule is None:
            return None

        allowed_updates = {
            "threshold", "webhook_url", "is_active", "operator",
            "metric_name", "window_size", "service_name",
        }
        for field, value in updates.items():
            if field in allowed_updates:
                setattr(rule, field, value)

        self.session.commit()
        return _rule_to_dict(rule)

    def delete_rule(self, rule_id: int) -> bool:
        """Delete an SLA rule. Returns True if deleted, False if not found."""
        rule = self.session.get(SLARule, rule_id)
        if rule is None:
            return False

        self.session.delete(rule)
        self.session.commit()
        return True

    # ------------------------------------------------------------------
    # Evaluation
    # ------------------------------------------------------------------

    def evaluate_rules(self) -> list:
        """
        Evaluate all active SLA rules against current metrics.

        For each active rule:
        1. Query latest metric value for the rule's service/metric/window
        2. Compare against threshold using rule's operator
        3. If violated: persist violation, dispatch webhook
        4. Deduplicate: skip if same violation detected within last window period

        Returns:
            List of new violation dicts
        """
        new_violations = []

        active_rules = (
            self.session.query(SLARule).filter(SLARule.is_active == True).all()  # noqa: E712
        )

        for rule in active_rules:
            metric = self._get_latest_metric(rule.service_name, rule.window_size)
            if metric is None:
                continue

            attr_name = _METRIC_ATTR_MAP.get(rule.metric_name)
            if attr_name is None:
                continue

            observed_value = getattr(metric, attr_name, None)
            if observed_value is None:
                continue

            if not self._check_threshold(observed_value, rule.operator, rule.threshold):
                # No violation
                continue

            # Check for duplicate
            if self._deduplicate_violation(rule.id, metric.window_start):
                logger.debug(
                    "Skipping duplicate violation for rule %s at window %s",
                    rule.id,
                    metric.window_start,
                )
                continue

            # Record violation
            violation = SLAViolation(
                rule_id=rule.id,
                observed_value=observed_value,
                threshold=rule.threshold,
                window_start=metric.window_start,
                window_end=metric.window_end,
                webhook_dispatched=False,
                webhook_response_code=None,
                deduplicated=False,
                detected_at=datetime.utcnow(),
            )

            # Dispatch webhook before persisting so we can capture response
            status_code = None
            if rule.webhook_url:
                payload = {
                    "rule_name": rule.name,
                    "service_name": rule.service_name,
                    "metric_name": rule.metric_name,
                    "observed_value": observed_value,
                    "threshold": rule.threshold,
                    "operator": rule.operator,
                    "window_start": metric.window_start.isoformat() if isinstance(metric.window_start, datetime) else str(metric.window_start),
                    "window_end": metric.window_end.isoformat() if isinstance(metric.window_end, datetime) else str(metric.window_end),
                }
                status_code = self._dispatch_webhook(rule.webhook_url, payload)

            violation.webhook_dispatched = status_code is not None
            violation.webhook_response_code = status_code

            self.session.add(violation)
            try:
                self.session.commit()
                self.session.refresh(violation)
            except Exception:
                pass

            # Attach rule for dict conversion
            violation.rule = rule
            new_violations.append(_violation_to_dict(violation))

        return new_violations

    def _get_latest_metric(self, service_name: str, window_size: str):
        """Query the latest MetricRollup for the given service and window."""
        try:
            return (
                self.session.query(MetricRollup)
                .filter(MetricRollup.service_name == service_name)
                .filter(MetricRollup.window_size == window_size)
                .order_by(MetricRollup.window_end)
                .first()
            )
        except Exception:
            return None

    def get_violations(
        self,
        service_name: Optional[str] = None,
        rule_id: Optional[int] = None,
        limit: int = 50,
    ) -> tuple:
        """Query SLA violations with filters. Returns (violations, total_count)."""
        query = self.session.query(SLAViolation).join(SLARule)

        if service_name is not None:
            query = query.filter(SLARule.service_name == service_name)

        if rule_id is not None:
            query = query.filter(SLAViolation.rule_id == rule_id)

        total = query.count()
        violations = query.limit(limit).all()

        return [_violation_to_dict(v) for v in violations], total

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _check_threshold(self, value: float, operator: str, threshold: float) -> bool:
        """
        Check if a value violates the SLA threshold.

        Returns True if violated (i.e., the SLA condition is NOT met).

        Operators express what the value SHOULD satisfy:
          - "lt":  value should be < threshold  -> violated if value >= threshold
          - "gt":  value should be > threshold  -> violated if value <= threshold
          - "lte": value should be <= threshold -> violated if value > threshold
          - "gte": value should be >= threshold -> violated if value < threshold
        """
        if operator == "lt":
            return value >= threshold
        elif operator == "gt":
            return value <= threshold
        elif operator == "lte":
            return value > threshold
        elif operator == "gte":
            return value < threshold
        else:
            raise ValueError(
                f"Unknown operator '{operator}'. Valid operators: {self.VALID_OPERATORS}"
            )

    def _dispatch_webhook(self, url: str, payload: dict) -> Optional[int]:
        """
        Send webhook notification with exponential-backoff retry logic.

        Returns HTTP status code on success, or None if all retries failed.
        """
        for attempt in range(self.MAX_WEBHOOK_RETRIES):
            try:
                response = requests.post(
                    url,
                    json=payload,
                    timeout=self.WEBHOOK_TIMEOUT,
                )
                return response.status_code
            except Exception as exc:
                logger.warning(
                    "Webhook dispatch attempt %d/%d failed for %s: %s",
                    attempt + 1,
                    self.MAX_WEBHOOK_RETRIES,
                    url,
                    exc,
                )
                if attempt < self.MAX_WEBHOOK_RETRIES - 1:
                    backoff = 2 ** attempt
                    time.sleep(backoff)

        return None

    def _deduplicate_violation(self, rule_id: int, window_start: datetime) -> bool:
        """
        Check if a violation was already recorded for the same rule and window.
        Returns True if duplicate (should be skipped).
        """
        existing = (
            self.session.query(SLAViolation)
            .filter(SLAViolation.rule_id == rule_id)
            .filter(SLAViolation.window_start == window_start)
            .first()
        )
        return existing is not None
