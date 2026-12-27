# =============================================================================
# alert_service.py — Moteur d'alertes
# -----------------------------------------------------------------------------
# Evalue les règles après ingestion. Supporte règles simples (legacy) et
# multi-conditions (all/any) avec fraîcheur max_age_seconds.
# =============================================================================

from datetime import datetime, timezone
from sqlalchemy.orm import Session
from sqlalchemy import select, desc

from backend.app.db.models import AlertRule, Alert, Measurement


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
    if operator == "eq":
        return value == threshold
    return False


def _rule_conditions(rule: AlertRule) -> list[dict]:
    conds = rule.conditions_json if isinstance(rule.conditions_json, list) and rule.conditions_json else None
    if conds:
        return conds
    return [{
        "device_id": rule.device_id,
        "metric": rule.metric,
        "operator": rule.operator,
        "threshold": rule.threshold,
    }]


def _latest_measurement(db: Session, device_id: int, metric: str) -> Measurement | None:
    stmt = (
        select(Measurement)
        .where(Measurement.device_id == device_id, Measurement.metric == metric)
        .order_by(desc(Measurement.measured_at), desc(Measurement.id))
        .limit(1)
    )
    return db.scalars(stmt).first()


def _is_fresh(measurement: Measurement, max_age_seconds: int | None, reference: datetime) -> bool:
    if max_age_seconds is None:
        return True
    age = (reference - measurement.measured_at).total_seconds()
    return age <= max_age_seconds


def _condition_result(db: Session, cond: dict, max_age_seconds: int | None, reference: datetime) -> tuple[str, dict | None]:
    device_id = cond.get("device_id")
    metric = cond.get("metric")
    operator = cond.get("operator")
    threshold = cond.get("threshold")
    if device_id is None or not metric or not operator or threshold is None:
        return "unknown", None
    m = _latest_measurement(db, int(device_id), str(metric))
    if not m:
        return "unknown", None
    if not _is_fresh(m, max_age_seconds, reference):
        return "unknown", {
            "device_id": m.device_id,
            "metric": m.metric,
            "measurement_id": m.id,
            "value": m.value,
            "unit": m.unit,
            "timestamp": m.measured_at.isoformat() if m.measured_at else None,
            "operator": operator,
            "threshold": threshold,
            "stale": True,
        }
    ok = _matches(str(operator), float(m.value), float(threshold))
    snap = {
        "device_id": m.device_id,
        "metric": m.metric,
        "measurement_id": m.id,
        "value": m.value,
        "unit": m.unit,
        "timestamp": m.measured_at.isoformat() if m.measured_at else None,
        "operator": operator,
        "threshold": threshold,
        "stale": False,
    }
    return ("true" if ok else "false"), snap


def evaluate_measurement(db: Session, measurement: Measurement) -> list[Alert]:
    """Evaluate active rules impacted by this measurement's device+metric."""
    stmt = select(AlertRule).where(AlertRule.is_active.is_(True))
    rules = list(db.scalars(stmt).all())
    created_or_updated: list[Alert] = []
    reference = measurement.measured_at or _utcnow()

    for rule in rules:
        conditions = _rule_conditions(rule)
        # only evaluate rules that reference this measurement's device+metric
        impacted = any(int(c.get("device_id", -1)) == measurement.device_id and str(c.get("metric")) == measurement.metric for c in conditions)
        if not impacted:
            continue

        results: list[str] = []
        snapshots: list[dict] = []
        for cond in conditions:
            status, snap = _condition_result(db, cond, rule.max_age_seconds, reference)
            results.append(status)
            if snap:
                snapshots.append(snap)

        mode = (rule.condition_mode or "all").lower()
        if mode == "any":
            if any(r == "true" for r in results):
                overall = "true"
            elif all(r == "false" for r in results):
                overall = "false"
            else:
                overall = "unknown"  # mix false/unknown
        else:  # all
            if any(r == "false" for r in results):
                overall = "false"
            elif all(r == "true" for r in results):
                overall = "true"
            else:
                overall = "unknown"

        active_stmt = select(Alert).where(Alert.rule_id == rule.id, Alert.status == "active").order_by(Alert.id.desc())
        active_alert = db.scalars(active_stmt).first()

        if overall == "true":
            if active_alert:
                continue
            # build message/snapshot
            first = conditions[0]
            trigger_snap = [s for s in snapshots if not s.get("stale")]
            alert = Alert(
                device_id=rule.device_id or measurement.device_id,
                measurement_id=measurement.id,
                rule_id=rule.id,
                metric=str(first.get("metric", measurement.metric)),
                value=float(measurement.value),
                threshold=float(first.get("threshold", 0)),
                severity=rule.severity,
                message=f"Règle #{rule.id} déclenchée ({mode}) sur {len(trigger_snap)} condition(s)",
                status="active",
                created_at=_utcnow(),
                trigger_snapshot=trigger_snap,
            )
            db.add(alert)
            db.flush()
            created_or_updated.append(alert)
        elif overall == "false":
            if active_alert:
                active_alert.status = "resolved"
                active_alert.resolved_at = _utcnow()
                active_alert.resolved_reason = "condition_cleared"
                db.add(active_alert)
                created_or_updated.append(active_alert)
        # unknown => no-op
    return created_or_updated
