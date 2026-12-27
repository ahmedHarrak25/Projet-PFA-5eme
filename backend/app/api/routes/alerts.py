# =============================================================================
# routes/alerts.py — API des règles d'alerte et des alertes
# =============================================================================

from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import select, desc

from backend.app.db.database import get_db
from backend.app.db.models import AlertRule, Alert, Device
from backend.app.schemas.alert import AlertRuleCreate, AlertRuleUpdate, AlertRuleOut, AlertOut

router = APIRouter(tags=["alerts"])


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _resolve_active_alerts_of_rule(db: Session, rule_id: int, reason: str = "rule_disabled") -> None:
    active = db.scalars(select(Alert).where(Alert.rule_id == rule_id, Alert.status == "active")).all()
    for a in active:
        a.status = "resolved"
        a.resolved_at = _utcnow()
        a.resolved_reason = reason
        db.add(a)


def _normalize_rule_payload(payload: AlertRuleCreate) -> dict:
    data = payload.model_dump()
    conditions = data.pop("conditions", None) or []
    data["conditions_json"] = [c for c in conditions]
    # keep legacy columns aligned to first condition
    if conditions:
        first = conditions[0]
        data["device_id"] = first["device_id"]
        data["metric"] = first["metric"]
        data["operator"] = first["operator"]
        data["threshold"] = first["threshold"]
    data.setdefault("condition_mode", "all")
    return data


def _rule_to_out(rule: AlertRule) -> dict:
    # Pydantic from_attributes handles most; ensure conditions alias
    return {
        "id": rule.id,
        "device_id": rule.device_id,
        "metric": rule.metric,
        "operator": rule.operator,
        "threshold": rule.threshold,
        "severity": rule.severity,
        "is_active": rule.is_active,
        "condition_mode": rule.condition_mode or "all",
        "max_age_seconds": rule.max_age_seconds,
        "conditions": rule.conditions_json,
        "created_at": rule.created_at,
    }


@router.post("/alert-rules", response_model=AlertRuleOut, status_code=201)
def create_rule(payload: AlertRuleCreate, db: Session = Depends(get_db)):
    data = _normalize_rule_payload(payload)
    # validate all referenced devices exist
    for cond in (data.get("conditions_json") or []):
        if not db.get(Device, cond["device_id"]):
            raise HTTPException(status_code=404, detail=f"Appareil introuvable: {cond['device_id']}")
    rule = AlertRule(**data)
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return _rule_to_out(rule)


@router.get("/alert-rules", response_model=list[AlertRuleOut])
def list_rules(device_id: int | None = Query(default=None), db: Session = Depends(get_db)):
    stmt = select(AlertRule).order_by(AlertRule.id.desc())
    if device_id is not None:
        stmt = stmt.where(AlertRule.device_id == device_id)
    return [_rule_to_out(r) for r in db.scalars(stmt).all()]


@router.put("/alert-rules/{rule_id}", response_model=AlertRuleOut)
def update_rule(rule_id: int, payload: AlertRuleUpdate, db: Session = Depends(get_db)):
    rule = db.get(AlertRule, rule_id)
    if not rule:
        raise HTTPException(status_code=404, detail="Règle introuvable")
    changes = payload.model_dump(exclude_unset=True)
    conditions = changes.pop("conditions", None)
    if conditions is not None:
        rule.conditions_json = [c for c in conditions]
        if conditions:
            first = conditions[0]
            rule.device_id = first["device_id"]
            rule.metric = first["metric"]
            rule.operator = first["operator"]
            rule.threshold = first["threshold"]
            for cond in conditions:
                if not db.get(Device, cond["device_id"]):
                    raise HTTPException(status_code=404, detail=f"Appareil introuvable: {cond['device_id']}")
    for k, v in changes.items():
        setattr(rule, k, v)
    if changes.get("is_active") is False:
        _resolve_active_alerts_of_rule(db, rule.id, reason="rule_disabled")
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return _rule_to_out(rule)


@router.delete("/alert-rules/{rule_id}", status_code=204)
def delete_rule(rule_id: int, db: Session = Depends(get_db)):
    rule = db.get(AlertRule, rule_id)
    if not rule:
        raise HTTPException(status_code=404, detail="Règle introuvable")
    _resolve_active_alerts_of_rule(db, rule.id, reason="rule_deleted")
    db.commit()
    db.delete(rule)
    db.commit()
    return None


@router.get("/alerts", response_model=list[AlertOut])
def list_alerts(status: str | None = Query(default=None), device_id: int | None = Query(default=None), db: Session = Depends(get_db)):
    stmt = select(Alert).order_by(desc(Alert.created_at), desc(Alert.id))
    if status:
        stmt = stmt.where(Alert.status == status)
    if device_id is not None:
        stmt = stmt.where(Alert.device_id == device_id)
    return list(db.scalars(stmt).all())


@router.get("/alerts/{alert_id}", response_model=AlertOut)
def get_alert(alert_id: int, db: Session = Depends(get_db)):
    alert = db.get(Alert, alert_id)
    if not alert:
        raise HTTPException(status_code=404, detail="Alerte introuvable")
    return alert


@router.patch("/alerts/{alert_id}/acknowledge", response_model=AlertOut)
def acknowledge_alert(alert_id: int, db: Session = Depends(get_db)):
    alert = db.get(Alert, alert_id)
    if not alert:
        raise HTTPException(status_code=404, detail="Alerte introuvable")
    if alert.acknowledged_at is None:
        alert.acknowledged_at = _utcnow()
        db.add(alert)
        db.commit()
        db.refresh(alert)
    return alert


@router.patch("/alerts/{alert_id}/resolve", response_model=AlertOut)
def resolve_alert(alert_id: int, db: Session = Depends(get_db)):
    alert = db.get(Alert, alert_id)
    if not alert:
        raise HTTPException(status_code=404, detail="Alerte introuvable")
    if alert.status != "resolved":
        alert.status = "resolved"
        alert.resolved_at = datetime.now(timezone.utc)
        alert.resolved_reason = "manual"
        db.add(alert)
        db.commit()
        db.refresh(alert)
    return alert
