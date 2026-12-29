"""Crée (ou promeut) un administrateur. Usage : python create_admin.py EMAIL MOT_DE_PASSE "Nom" """
import sys

from sqlalchemy import select

import core.models  # noqa: F401
from core.database import Base, SessionLocal, engine
from core.migrations import migrate
from core.models import User
from core.security import hash_password

if len(sys.argv) < 3:
    raise SystemExit('Usage : python create_admin.py EMAIL MOT_DE_PASSE ["Nom complet"]')

email, password = sys.argv[1].lower(), sys.argv[2]
full_name = sys.argv[3] if len(sys.argv) > 3 else "Administrateur"
if len(password) < 8:
    raise SystemExit("Le mot de passe doit contenir au moins 8 caractères")

Base.metadata.create_all(engine)
migrate(engine)
with SessionLocal() as db:
    user = db.scalar(select(User).where(User.email == email))
    if user:
        user.role, user.is_active = "admin", True
        user.password_hash = hash_password(password)
        print(f"Compte existant promu administrateur : {email}")
    else:
        db.add(User(email=email, password_hash=hash_password(password), full_name=full_name, role="admin"))
        print(f"Administrateur créé : {email}")
    db.commit()
