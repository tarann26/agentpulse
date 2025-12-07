"""
SLA evaluation background worker.

Evaluates all active SLA rules on a configurable polling interval and
dispatches webhook notifications for detected violations.
"""
import time
import logging

from app import create_app
from app.services.sla_engine import SLAEngine

logger = logging.getLogger(__name__)


def run_sla_worker(poll_interval: int = 60) -> None:
    """
    Start the SLA evaluation background worker.

    Runs in an infinite loop:
    1. Create a new DB session via app context
    2. Call SLAEngine.evaluate_rules()
    3. Log violations found
    4. Sleep for poll_interval seconds

    Args:
        poll_interval: Seconds between evaluation cycles
    """
    app = create_app()

    while True:
        with app.app_context():
            try:
                from app import get_db_session
                session = get_db_session()
                engine = SLAEngine(session=session)
                violations = engine.evaluate_rules()

                if violations:
                    logger.info(
                        "SLA worker: %d new violation(s) detected", len(violations)
                    )
                    for v in violations:
                        logger.info(
                            "Violation: rule=%s service=%s value=%.4f threshold=%.4f",
                            v.get("rule_name"),
                            v.get("service_name", ""),
                            v.get("observed_value", 0),
                            v.get("threshold", 0),
                        )
                else:
                    logger.debug("SLA worker: no violations in this cycle")

            except Exception as exc:
                logger.exception("SLA worker evaluation error: %s", exc)

        time.sleep(poll_interval)


if __name__ == "__main__":
    # Entry point: python -m app.workers.sla_worker
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(name)s %(levelname)s %(message)s",
    )

    try:
        from app.config import Config
        poll_interval = Config.SLA_POLL_INTERVAL
    except Exception:
        poll_interval = 60

    run_sla_worker(poll_interval=poll_interval)
