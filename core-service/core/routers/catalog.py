from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.database import get_db
from core.deps import get_current_user, require_teacher
from core.errors import AppError
from core.models import Module, Notion, User
from core.schemas import ModuleCreate, ModuleOut, NotionCreate, NotionOut

router = APIRouter(tags=["Modules et notions"])


def notion_out(n: Notion) -> NotionOut:
    return NotionOut(
        id=n.id,
        module_id=n.module_id,
        name=n.name,
        description=n.description,
        prerequisite_ids=[p.id for p in n.prerequisites],
    )


@router.get("/modules", response_model=list[ModuleOut], summary="Lister les modules")
def list_modules(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return db.scalars(select(Module).order_by(Module.id)).all()


@router.post("/modules", status_code=201, response_model=ModuleOut, summary="Créer un module (enseignant)")
def create_module(body: ModuleCreate, db: Session = Depends(get_db), _: User = Depends(require_teacher)):
    module = Module(name=body.name, description=body.description)
    db.add(module)
    db.commit()
    db.refresh(module)
    return module


@router.get("/notions", response_model=list[NotionOut], summary="Lister les notions (filtrables par module)")
def list_notions(
    module_id: Optional[int] = None, db: Session = Depends(get_db), _: User = Depends(get_current_user)
):
    query = select(Notion).order_by(Notion.id)
    if module_id is not None:
        query = query.where(Notion.module_id == module_id)
    return [notion_out(n) for n in db.scalars(query).all()]


@router.post("/notions", status_code=201, response_model=NotionOut, summary="Créer une notion et ses prérequis (enseignant)")
def create_notion(body: NotionCreate, db: Session = Depends(get_db), _: User = Depends(require_teacher)):
    if db.get(Module, body.module_id) is None:
        raise AppError(404, "module_not_found", "Module introuvable")
    prerequisites = []
    for pid in sorted(set(body.prerequisite_ids)):
        prereq = db.get(Notion, pid)
        if prereq is None:
            raise AppError(404, "prerequisite_not_found", f"Notion prérequise {pid} introuvable")
        prerequisites.append(prereq)
    notion = Notion(module_id=body.module_id, name=body.name, description=body.description)
    notion.prerequisites = prerequisites
    db.add(notion)
    db.commit()
    db.refresh(notion)
    return notion_out(notion)
