# =============================================================================
# routes/alerts.py — API des règles d'alerte et des alertes
# -----------------------------------------------------------------------------
#   POST   /api/v1/alert-rules              créer une règle (ex : temperature > 30)
#   GET    /api/v1/alert-rules?device_id=   lister les règles
#   PUT    /api/v1/alert-rules/{id}         modifier une règle
#   DELETE /api/v1/alert-rules/{id}         supprimer une règle
#   GET    /api/v1/alerts?status=active     lister les alertes
#   PATCH  /api/v1/alerts/{id}/resolve      marquer une alerte comme résolue (à la main)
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


def _resolve_active_alerts_of_rule(db: Session, rule_id: int) -> None:
    """Passe en "resolved" les alertes encore actives d'une règle.
    Utilisé quand on désactive une règle : sinon son alerte resterait active
    pour toujours (la règle n'étant plus évaluée, elle ne pourrait jamais se résoudre)."""
    active = db.scalars(select(Alert).where(Alert.rule_id == rule_id, Alert.status == "active")).all()
    for a in active:
        a.status = "resolved"
        a.resolved_at = _utcnow()
        db.add(a)


@router.post("/alert-rules", response_model=AlertRuleOut, status_code=201)
def create_rule(payload: AlertRuleCreate, db: Session = Depends(get_db)):
    # Une règle doit concerner un appareil qui existe vraiment (sinon 404)
    if not db.get(Device, payload.device_id):
        raise HTTPException(status_code=404, detail="Appareil introuvable")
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
    # On ne modifie que les champs envoyés
    changes = payload.model_dump(exclude_unset=True)
    for k, v in changes.items():
        setattr(rule, k, v)
    # Règle désactivée : on clôt son alerte en cours
    if changes.get("is_active") is False:
        _resolve_active_alerts_of_rule(db, rule.id)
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
    # Les plus récentes d'abord ; filtres facultatifs par statut et par appareil
    stmt = select(Alert).order_by(desc(Alert.created_at), desc(Alert.id))
    if status:
        stmt = stmt.where(Alert.status == status)
    if device_id is not None:
        stmt = stmt.where(Alert.device_id == device_id)
    return list(db.scalars(stmt).all())


@router.patch("/alerts/{alert_id}/resolve", response_model=AlertOut)
def resolve_alert(alert_id: int, db: Session = Depends(get_db)):
    """Résolution manuelle (bouton "Résoudre" de la page Alertes)."""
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
