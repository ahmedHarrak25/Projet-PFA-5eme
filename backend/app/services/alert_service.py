# =============================================================================
# alert_service.py — Moteur d'alertes (commun aux 3 protocoles)
# -----------------------------------------------------------------------------
# Appelé après CHAQUE nouvelle mesure. Pour chaque règle active qui concerne
# cet appareil et cette métrique :
#   - seuil franchi + aucune alerte en cours   -> on crée une alerte "active"
#   - seuil franchi + alerte déjà en cours     -> on ne fait rien (anti-doublon)
#   - retour à la normale + alerte en cours    -> on passe l'alerte en "resolved"
#
# Exemple avec la règle temperature > 30 :
#   32 -> alerte créée | 35 -> rien (déjà en alerte) | 25 -> alerte résolue
# =============================================================================

from datetime import datetime, timezone
from sqlalchemy.orm import Session
from sqlalchemy import select

from backend.app.db.models import AlertRule, Alert, Measurement, Device


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _matches(operator: str, value: float, threshold: float) -> bool:
    """Compare la valeur au seuil selon l'opérateur de la règle.
    gt = plus grand que (>), gte = plus grand ou égal (>=),
    lt = plus petit que (<), lte = plus petit ou égal (<=)."""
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
    # 1) Les règles actives de cet appareil pour cette métrique
    stmt = select(AlertRule).where(
        AlertRule.device_id == measurement.device_id,
        AlertRule.metric == measurement.metric,
        AlertRule.is_active.is_(True),
    )
    rules = list(db.scalars(stmt).all())
    created_or_updated: list[Alert] = []

    for rule in rules:
        breached = _matches(rule.operator, measurement.value, rule.threshold)  # seuil franchi ?
        # 2) Y a-t-il déjà une alerte "active" pour cette règle ?
        active_stmt = select(Alert).where(
            Alert.rule_id == rule.id,
            Alert.status == "active",
        ).order_by(Alert.id.desc())
        active_alert = db.scalars(active_stmt).first()

        if breached:
            if active_alert:
                # déjà en alerte : on n'en crée pas une deuxième (anti-doublon)
                continue
            # 3) Nouvelle alerte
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
                # 4) Retour à la normale : l'alerte est résolue automatiquement
                active_alert.status = "resolved"
                active_alert.resolved_at = _utcnow()
                db.add(active_alert)
                created_or_updated.append(active_alert)

    # Pas de commit ici : c'est ingest_measurements() qui enregistre tout en une fois
    return created_or_updated
