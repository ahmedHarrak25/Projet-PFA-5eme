# =============================================================================
# database.py — Connexion à la base de données SQLite
# -----------------------------------------------------------------------------
# SQLAlchemy est un ORM : un outil qui permet de manipuler la base avec des
# objets Python (Device, Measurement...) au lieu d'écrire du SQL à la main.
#   - engine       : la "porte d'accès" à la base (un seul pour toute l'appli)
#   - SessionLocal : fabrique des "sessions" ; une session = une conversation
#                    avec la base (lire, ajouter, puis valider avec commit)
#   - Base         : classe mère de tous les modèles (tables)
# =============================================================================

from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase

from backend.app.core.config import settings


def _ensure_sqlite_dir(database_url: str) -> None:
    """Crée le dossier data/ s'il n'existe pas (SQLite ne le crée pas tout seul)."""
    if database_url.startswith("sqlite:///"):
        db_path = database_url.replace("sqlite:///", "", 1)
        # handle relative paths like ./data/iot_platform.db
        p = Path(db_path)
        if not p.is_absolute():
            # chemin relatif au dossier depuis lequel on lance uvicorn (racine du projet)
            p = Path.cwd() / p
        p.parent.mkdir(parents=True, exist_ok=True)


_ensure_sqlite_dir(settings.database_url)

# check_same_thread=False : autorise plusieurs threads (FastAPI, MQTT, CoAP)
# à utiliser SQLite. Chaque thread garde quand même sa propre session.
connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, connect_args=connect_args, future=True)
# autocommit=False : rien n'est enregistré définitivement tant qu'on n'appelle pas db.commit()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


class Base(DeclarativeBase):
    pass


def get_db():
    """Fournit une session à chaque requête HTTP, puis la ferme automatiquement.

    Utilisée dans les routes avec `db: Session = Depends(get_db)` :
    FastAPI appelle cette fonction pour nous (c'est "l'injection de dépendance").
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
