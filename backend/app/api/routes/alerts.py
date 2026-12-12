from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import select, desc

from backend.app.db.database import get_db
from backend.app.db.models import AlertRule, Alert
from backend.app.schemas.alert import AlertRuleCreate, AlertRuleUpdate, AlertRuleOut, AlertOut

router = APIRouter(tags=["alerts"])


@router.post("/alert-rules", response_model=AlertRuleOut, status_code=201)
def create_rule(payload: AlertRuleCreate, db: Session = Depends(get_db)):
    rule = AlertRule(**payload.model_dump())
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return rule


@router.get("/alert-rules", response_model=list[AlertRuleOut])
def list_rules(device_id: int | None = Query(default=None), db: Session = Depends(get_db)):
    stmt = select(AlertRule).order_by(AlertRule.id.desc())
    if device_id is not None:
        stmt = stmt.where(AlertRule.device_id == device_id)
    return list(db.scalars(stmt).all())


@router.put("/alert-rules/{rule_id}", response_model=AlertRuleOut)
def update_rule(rule_id: int, payload: AlertRuleUpdate, db: Session = Depends(get_db)):
    rule = db.get(AlertRule, rule_id)
    if not rule:
        raise HTTPException(status_code=404, detail="Règle introuvable")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(rule, k, v)
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return rule


@router.delete("/alert-rules/{rule_id}", status_code=204)
def delete_rule(rule_id: int, db: Session = Depends(get_db)):
    rule = db.get(AlertRule, rule_id)
    if not rule:
        raise HTTPException(status_code=404, detail="Règle introuvable")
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


@router.patch("/alerts/{alert_id}/resolve", response_model=AlertOut)
def resolve_alert(alert_id: int, db: Session = Depends(get_db)):
    alert = db.get(Alert, alert_id)
    if not alert:
        raise HTTPException(status_code=404, detail="Alerte introuvable")
    if alert.status != "resolved":
        alert.status = "resolved"
        alert.resolved_at = datetime.now(timezone.utc)
        db.add(alert)
        db.commit()
        db.refresh(alert)
    return alert
