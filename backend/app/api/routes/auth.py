from fastapi import APIRouter, Depends, HTTPException, Request
from collections import OrderedDict
from threading import Lock
from time import monotonic
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, Field
from sqlalchemy import delete, select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.db.database import get_db
from backend.app.db.models import Device, LoginSession, Measurement, User, UserDeviceGrant
from backend.app.services.auth_service import (
    admin_user, bearer, current_user, hash_password, issue_session,
    revoke_sessions, token_digest, verify_password, visible_device_ids,
)

router = APIRouter(tags=["authentication"])
_attempts = OrderedDict()
_attempt_lock = Lock()


def check_login_rate(request: Request):
    address = request.client.host if request.client else "unknown"
    now = monotonic()
    with _attempt_lock:
        start, count = _attempts.get(address, (now, 0))
        if now - start >= 60:
            start, count = now, 0
        if count >= 20:
            raise HTTPException(status_code=429, detail="Trop de tentatives, réessayez plus tard",
                                headers={"Retry-After": "60"})
        _attempts[address] = (start, count + 1)
        _attempts.move_to_end(address)
        if len(_attempts) > 10000:
            _attempts.popitem(last=False)


class LoginInput(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=128)


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=100, pattern=r"^[a-zA-Z0-9_.-]+$")
    password: str = Field(min_length=12, max_length=128)
    device_ids: list[int] = Field(default_factory=list, max_length=1000)


class UserUpdate(BaseModel):
    device_ids: list[int] | None = Field(default=None, max_length=1000)
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=12, max_length=128)


def user_view(db: Session, user: User):
    ids = list(db.scalars(select(UserDeviceGrant.device_id).where(
        UserDeviceGrant.user_id == user.id).order_by(UserDeviceGrant.device_id)))
    return {"id": user.id, "username": user.username, "role": user.role,
            "is_active": user.is_active, "device_ids": ids}


def set_grants(db: Session, user_id: int, ids: list[int]):
    unique = set(ids)
    found = set(db.scalars(select(Device.id).where(Device.id.in_(unique))))
    if found != unique:
        raise HTTPException(status_code=422, detail="Appareil inconnu")
    db.execute(delete(UserDeviceGrant).where(UserDeviceGrant.user_id == user_id))
    db.add_all(UserDeviceGrant(user_id=user_id, device_id=i) for i in unique)


@router.post("/auth/login")
def login(payload: LoginInput, request: Request, db: Session = Depends(get_db)):
    check_login_rate(request)
    user = db.scalar(select(User).where(User.username == payload.username))
    if not user or not verify_password(payload.password, user.password_hash) or not user.is_active:
        raise HTTPException(status_code=401, detail="Identifiants invalides")
    return {"token": issue_session(db, user), "user": user_view(db, user)}


@router.get("/auth/me")
def me(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return user_view(db, user)


@router.post("/auth/logout")
def logout(user: User = Depends(current_user),
           credentials: HTTPAuthorizationCredentials = Depends(bearer),
           db: Session = Depends(get_db)):
    db.execute(delete(LoginSession).where(LoginSession.token_hash == token_digest(credentials.credentials)))
    db.commit()
    return {"status": "ok"}


@router.get("/auth/devices")
def visible_devices(user: User = Depends(current_user), db: Session = Depends(get_db)):
    ids = visible_device_ids(db, user)
    stmt = select(Device.id, Device.name).order_by(Device.name)
    if ids is not None:
        stmt = stmt.where(Device.id.in_(ids))
    return [{"id": row.id, "name": row.name} for row in db.execute(stmt)]


@router.get("/auth/devices/{device_id}/metrics")
def visible_metrics(device_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    from backend.app.services.auth_service import require_device_access
    require_device_access(db, user, device_id)
    rows = db.execute(select(Measurement.metric, func.max(Measurement.unit))
                      .where(Measurement.device_id == device_id)
                      .group_by(Measurement.metric).order_by(Measurement.metric))
    return {"device_id": device_id, "metrics": [{"metric": r[0], "unit": r[1]} for r in rows]}


@router.get("/users")
def list_users(admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    return [user_view(db, u) for u in db.scalars(select(User).order_by(User.id))]


@router.post("/users", status_code=201)
def create_user(payload: UserCreate, admin: User = Depends(admin_user), db: Session = Depends(get_db)):
    user = User(username=payload.username, password_hash=hash_password(payload.password), role="user")
    try:
        db.add(user)
        db.flush()
        set_grants(db, user.id, payload.device_ids)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Nom déjà utilisé")
    return user_view(db, user)


@router.put("/users/{user_id}")
def update_user(user_id: int, payload: UserUpdate, admin: User = Depends(admin_user),
                db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if not user or user.role != "user":
        raise HTTPException(status_code=404, detail="Utilisateur normal introuvable")
    if payload.device_ids is not None:
        set_grants(db, user.id, payload.device_ids)
    if payload.is_active is not None:
        user.is_active = payload.is_active
    if payload.password is not None:
        user.password_hash = hash_password(payload.password)
    if payload.password is not None or payload.is_active is False:
        revoke_sessions(db, user.id)
    db.commit()
    return user_view(db, user)
