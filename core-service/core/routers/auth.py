from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.database import get_db
from core.deps import get_current_user
from core.errors import AppError
from core.models import User
from core.schemas import LoginRequest, RegisterRequest, TokenResponse, UserOut, UserUpdate
from core.security import create_access_token, hash_password, verify_password

router = APIRouter(tags=["Authentification"])


@router.post("/auth/register", status_code=201, response_model=UserOut, summary="Créer un compte apprenant")
def register(body: RegisterRequest, db: Session = Depends(get_db)):
    email = body.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise AppError(409, "email_already_used", "E-mail déjà utilisé")
    user = User(email=email, password_hash=hash_password(body.password), full_name=body.full_name, role="learner")
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/auth/login", response_model=TokenResponse, summary="Se connecter")
def login(body: LoginRequest, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if user is None or not verify_password(body.password, user.password_hash):
        raise AppError(401, "invalid_credentials", "Identifiants invalides")
    if not user.is_active:
        raise AppError(403, "account_disabled", "Ce compte est désactivé. Contactez l'administrateur.")
    return TokenResponse(access_token=create_access_token(user.id, user.role))


@router.get("/users/me", response_model=UserOut, summary="Consulter son profil")
def read_me(user: User = Depends(get_current_user)):
    return user


@router.put("/users/me", response_model=UserOut, summary="Modifier son profil")
def update_me(body: UserUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if body.full_name is not None:
        user.full_name = body.full_name
    if body.teaching_module is not None:
        user.teaching_module = body.teaching_module.strip() or None
    if body.password is not None:
        user.password_hash = hash_password(body.password)
    db.commit()
    db.refresh(user)
    return user
