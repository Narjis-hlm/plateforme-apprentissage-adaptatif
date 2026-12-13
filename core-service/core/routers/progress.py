import pandas as pd
from fastapi import APIRouter, Depends, Response
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from core import ai_client
from core.database import get_db, get_mongo
from core.deps import get_current_user
from core.errors import AppError
from core.mastery_logic import choose_next_step
from core.models import Mastery, Notion, User
from core.schemas import AttemptSummary, Dashboard, EvolutionPoint, MasteryItem, NextStep, RecommendationGroup, Resource
from core.services import fiche_done_set, mastery_item, notion_names

router = APIRouter(tags=["Parcours et progression"])


def _user_mastery(db: Session, user_id: int) -> list[MasteryItem]:
    names = notion_names(db)
    rows = db.scalars(select(Mastery).where(Mastery.user_id == user_id).order_by(Mastery.notion_id)).all()
    return [mastery_item(r, names) for r in rows]


@router.get("/mastery", response_model=list[MasteryItem], summary="Maîtrise de l'utilisateur par notion")
def get_mastery(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return _user_mastery(db, user.id)


@router.get("/path/next", response_model=NextStep, summary="Prochaine étape du parcours personnalisé")
def next_step(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    notions = db.scalars(select(Notion)).all()
    mastery = {m.notion_id: {"score": m.score, "level": m.level} for m in _user_mastery(db, user.id)}
    step = choose_next_step(
        notion_ids=[n.id for n in notions],
        prerequisites={n.id: [p.id for p in n.prerequisites] for n in notions},
        mastery=mastery,
        fiche_done=fiche_done_set(get_mongo(), user.id),
    )
    if step is None:
        return Response(status_code=204)
    step["notion_name"] = next(n.name for n in notions if n.id == step["notion_id"])
    return NextStep(**step)


@router.get("/recommendations", response_model=list[RecommendationGroup], summary="Ressources recommandées pour les lacunes de l'utilisateur")
def get_recommendations(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    groups = []
    for m in _user_mastery(db, user.id):
        if m.level != "gap":
            continue
        try:
            raw = ai_client.recommend(m.notion_id, level="gap", k=3)
        except AppError:
            raw = []
        resources = []
        for item in raw:
            try:
                resources.append(Resource.model_validate(item))
            except ValidationError:
                continue
        groups.append(RecommendationGroup(notion_id=m.notion_id, notion_name=m.notion_name or "", resources=resources))
    return groups


@router.get("/dashboard", response_model=Dashboard, summary="Données du tableau de bord de progression")
def get_dashboard(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    mastery = _user_mastery(db, user.id)
    attempts = list(get_mongo().attempts.find({"user_id": user.id}).sort("created_at", -1))
    history = [
        AttemptSummary(
            attempt_id=str(a["_id"]),
            quiz_id=a.get("quiz_id"),
            notion_id=a["notion_id"],
            score=a["score"],
            is_placement=a.get("is_placement"),
            created_at=a["created_at"],
        )
        for a in attempts
    ]
    evolution = []
    if attempts:
        df = pd.DataFrame({"date": [a["created_at"].date() for a in attempts], "score": [a["score"] for a in attempts]})
        daily = df.groupby("date")["score"].mean().reset_index().sort_values("date")
        evolution = [EvolutionPoint(date=r["date"], average_score=round(float(r["score"]), 4)) for _, r in daily.iterrows()]
    return Dashboard(
        mastery=mastery,
        history=history,
        evolution=evolution,
        to_review=[m for m in mastery if m.level in ("gap", "in_progress")],
    )
