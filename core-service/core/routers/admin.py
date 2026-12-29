"""Gestion des comptes, réservée à l'administrateur."""
from fastapi import APIRouter, Depends, Response
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from core.database import get_db, get_mongo
from core.deps import require_admin
from core.errors import AppError
from core.models import Document, Mastery, User
from core.schemas import AdminUserCreate, AdminUserOut, AdminUserUpdate
from core.security import hash_password

router = APIRouter(prefix="/admin/users", tags=["Administration"])


def _get(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise AppError(404, "user_not_found", "Utilisateur introuvable")
    return user


def _check_email(db: Session, email: str, user_id: int | None = None) -> None:
    other = db.scalar(select(User).where(User.email == email))
    if other and other.id != user_id:
        raise AppError(409, "email_already_used", "E-mail déjà utilisé")


@router.get("", response_model=list[AdminUserOut], summary="Lister les comptes")
def list_users(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    return db.scalars(select(User).order_by(User.id)).all()


@router.post("", status_code=201, response_model=AdminUserOut, summary="Créer un compte")
def create_user(body: AdminUserCreate, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    email = body.email.lower()
    _check_email(db, email)
    user = User(email=email, password_hash=hash_password(body.password), full_name=body.full_name,
                role=body.role, teaching_module=body.teaching_module if body.role == "teacher" else None)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.put("/{user_id}", response_model=AdminUserOut, summary="Modifier un compte")
def update_user(user_id: int, body: AdminUserUpdate, db: Session = Depends(get_db),
                admin: User = Depends(require_admin)):
    user = _get(db, user_id)
    if user.id == admin.id and (body.role not in (None, "admin") or body.is_active is False):
        raise AppError(409, "self_action", "Vous ne pouvez pas retirer vos propres droits")
    if body.email is not None:
        email = body.email.lower()
        _check_email(db, email, user.id)
        user.email = email
    if body.full_name is not None:
        user.full_name = body.full_name.strip() or None
    if body.role is not None:
        user.role = body.role
    if body.teaching_module is not None:
        user.teaching_module = body.teaching_module.strip() or None
    if user.role != "teacher":
        user.teaching_module = None
    if body.is_active is not None:
        user.is_active = body.is_active
    if body.password is not None:
        user.password_hash = hash_password(body.password)
    db.commit()
    db.refresh(user)
    return user


@router.delete("/{user_id}", status_code=204, summary="Supprimer un compte et ses données")
def delete_user(user_id: int, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    user = _get(db, user_id)
    if user.id == admin.id:
        raise AppError(409, "self_action", "Vous ne pouvez pas supprimer votre propre compte")
    mongo = get_mongo()
    mongo.attempts.delete_many({"user_id": user_id})
    mongo.events.delete_many({"user_id": user_id})
    db.execute(delete(Mastery).where(Mastery.user_id == user_id))
    # Les cours déposés par un enseignant restent disponibles.
    db.execute(update(Document).where(Document.uploaded_by == user_id).values(uploaded_by=None))
    db.delete(user)
    db.commit()
    return Response(status_code=204)
