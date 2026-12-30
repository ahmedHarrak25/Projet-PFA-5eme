"""Create the initial administrator interactively from the project root."""
from getpass import getpass
import re

from sqlalchemy import select

from backend.app.db.database import Base, engine, SessionLocal
from backend.app.db.models import User
from backend.app.services.auth_service import hash_password


def main():
    username = input("Nom administrateur : ").strip()
    if not re.fullmatch(r"[a-zA-Z0-9_.-]{3,100}", username):
        raise SystemExit("Nom invalide.")
    password = getpass("Mot de passe (12 caractères minimum) : ")
    if not 12 <= len(password) <= 128 or password != getpass("Confirmation : "):
        raise SystemExit("Mot de passe invalide ou confirmation différente.")
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        if db.scalar(select(User).where(User.username == username)):
            raise SystemExit("Ce nom existe déjà.")
        db.add(User(username=username, password_hash=hash_password(password), role="admin"))
        db.commit()
    print("Administrateur créé.")


if __name__ == "__main__":
    main()
