from datetime import datetime, timezone
from sqlalchemy.orm import Session
from sqlalchemy import select

from backend.app.db.models import AlertRule, Alert, Measurement, Device


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _matches(operator: str, value: float, threshold: float) -> bool:
    if operator == "gt":
        return value > threshold
    if operator == "gte":
        return value >= threshold
    if operator == "lt":
        return value < threshold
    if operator == "lte":
        return value <= threshold
    return False


def evaluate_measurement(db: Session, measurement: Measurement) -> list[Alert]:
    """Evaluate active rules for the measurement's device+metric.
    Creates alert when breached and no active alert exists for same rule.
    Resolves active alerts for same rule when value returns to normal.
    """
    stmt = select(AlertRule).where(
        AlertRule.device_id == measurement.device_id,
        AlertRule.metric == measurement.metric,
        AlertRule.is_active.is_(True),
    )
    rules = list(db.scalars(stmt).all())
    created_or_updated: list[Alert] = []

    for rule in rules:
        breached = _matches(rule.operator, measurement.value, rule.threshold)
        # find existing active alert for this rule
        active_stmt = select(Alert).where(
            Alert.rule_id == rule.id,
            Alert.status == "active",
        ).order_by(Alert.id.desc())
        active_alert = db.scalars(active_stmt).first()

        if breached:
            if active_alert:
                # no duplicate
                continue
            alert = Alert(
                device_id=measurement.device_id,
                measurement_id=measurement.id,
                rule_id=rule.id,
                metric=measurement.metric,
                value=measurement.value,
                threshold=rule.threshold,
                severity=rule.severity,
                message=(
                    f"{measurement.metric}={measurement.value} {rule.operator} {rule.threshold} "
                    f"(règle #{rule.id}, device #{measurement.device_id})"
                ),
                status="active",
                created_at=_utcnow(),
            )
            db.add(alert)
            created_or_updated.append(alert)
        else:
            if active_alert:
                active_alert.status = "resolved"
                active_alert.resolved_at = _utcnow()
                db.add(active_alert)
                created_or_updated.append(active_alert)

    # no commit here; caller owns transaction
    return created_or_updated
