"""Mise à niveau d'une base existante (exécutée au démarrage, sans effet si déjà faite)."""
from sqlalchemy import inspect, text


def migrate(engine) -> None:
    columns = {c["name"] for c in inspect(engine).get_columns("users")}
    with engine.begin() as conn:
        if "teaching_module" not in columns:
            conn.execute(text("ALTER TABLE users ADD COLUMN teaching_module VARCHAR(200)"))
        if "is_active" not in columns:
            # Première migration : les anciens « admin » étaient les enseignants.
            conn.execute(text("UPDATE users SET role = 'teacher' WHERE role = 'admin'"))
            conn.execute(text("ALTER TABLE users ADD COLUMN is_active BOOLEAN NOT NULL DEFAULT TRUE"))
