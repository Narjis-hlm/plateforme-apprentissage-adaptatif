from fastapi import APIRouter, Depends
from pydantic import ValidationError
from sqlalchemy.orm import Session

from core import ai_client
from core.database import get_db, get_mongo
from core.deps import get_current_user
from core.errors import AppError
from core.models import Notion, User
from core.schemas import Fiche, FicheRequest
from core.services import log_event

router = APIRouter(tags=["Fiches"])


@router.post("/fiches/generate", response_model=Fiche, summary="Générer une fiche de révision (ou un résumé)")
def generate_fiche(body: FicheRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if db.get(Notion, body.notion_id) is None:
        raise AppError(404, "notion_not_found", "Notion introuvable")
    data = ai_client.generate_fiche(body.notion_id, body.type)
    try:
        fiche = Fiche.model_validate(data)
    except ValidationError:
        raise AppError(502, "generation_failed", "Fiche invalide renvoyée par l'ai-service")
    log_event(get_mongo(), user.id, "fiche_generated", {"notion_id": body.notion_id, "fiche_id": fiche.fiche_id})
    return fiche
