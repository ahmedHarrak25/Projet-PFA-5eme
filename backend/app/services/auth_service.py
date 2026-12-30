"""Password hashing, opaque sessions and device access checks."""
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from backend.app.db.database import get_db
from backend.app.db.models import LoginSession, User, UserDeviceGrant

bearer = HTTPBearer(auto_error=False)


def utc_naive():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1)
    return f"scrypt:{salt.hex()}:{digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, salt, expected = stored.split(":")
        if scheme != "scrypt":
            return False
        digest = hashlib.scrypt(password.encode("utf-8"), salt=bytes.fromhex(salt), n=16384, r=8, p=1)
        return hmac.compare_digest(digest.hex(), expected)
    except (ValueError, TypeError):
        return False


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def issue_session(db: Session, user: User) -> str:
    token = secrets.token_urlsafe(32)
    db.execute(delete(LoginSession).where(LoginSession.expires_at <= utc_naive()))
    db.add(LoginSession(token_hash=token_digest(token), user_id=user.id,
                        expires_at=utc_naive() + timedelta(hours=8)))
    db.commit()
    return token


def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
                 db: Session = Depends(get_db)) -> User:
    if credentials and credentials.scheme.lower() == "bearer":
        session = db.get(LoginSession, token_digest(credentials.credentials))
        if session and session.expires_at > utc_naive():
            user = db.get(User, session.user_id)
            if user and user.is_active and user.role in ("admin", "user"):
                return user
    raise HTTPException(status_code=401, detail="Connexion requise", headers={"WWW-Authenticate": "Bearer"})


def admin_user(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Accès administrateur requis")
    return user


def visible_device_ids(db: Session, user: User) -> set[int] | None:
    if user.role == "admin":
        return None
    return set(db.scalars(select(UserDeviceGrant.device_id).where(UserDeviceGrant.user_id == user.id)))


def require_device_access(db: Session, user: User, device_id: int):
    allowed = visible_device_ids(db, user)
    if allowed is not None and device_id not in allowed:
        raise HTTPException(status_code=403, detail="Accès à cet appareil refusé")


def revoke_sessions(db: Session, user_id: int):
    db.execute(delete(LoginSession).where(LoginSession.user_id == user_id))
