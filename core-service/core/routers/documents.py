from typing import Optional

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from core import ai_client
from core.database import get_db
from core.deps import get_current_user, require_admin
from core.errors import AppError
from core.models import Document, Module, User
from core.schemas import DocumentOut

router = APIRouter(tags=["Documents"])


@router.get("/documents", response_model=list[DocumentOut], summary="Lister les documents de cours")
def list_documents(
    module_id: Optional[int] = None, db: Session = Depends(get_db), _: User = Depends(get_current_user)
):
    query = select(Document).order_by(Document.id)
    if module_id is not None:
        query = query.where(Document.module_id == module_id)
    return db.scalars(query).all()


@router.post("/documents", status_code=201, response_model=DocumentOut, summary="Déposer un document PDF (admin)")
def upload_document(
    file: UploadFile = File(...),
    module_id: int = Form(...),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    if db.get(Module, module_id) is None:
        raise AppError(404, "module_not_found", "Module introuvable")
    content = file.file.read()
    if not content.startswith(b"%PDF"):
        raise AppError(422, "invalid_file", "Le fichier doit être un PDF")

    doc = Document(module_id=module_id, uploaded_by=admin.id, filename=file.filename or "document.pdf", status="pending")
    db.add(doc)
    db.commit()
    db.refresh(doc)

    try:
        result = ai_client.ingest_document(content, doc.filename, doc.id, module_id)
        doc.status = "indexed" if result.get("status", "indexed") == "indexed" else "error"
    except AppError:
        doc.status = "error"
    db.commit()
    db.refresh(doc)
    return doc


@router.delete("/documents/{document_id}", status_code=204, summary="Supprimer un document et ses passages indexés (admin)")
def delete_document(document_id: int, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    doc = db.get(Document, document_id)
    if doc is None:
        raise AppError(404, "document_not_found", "Document introuvable")
    ai_client.delete_chunks(document_id)
    db.delete(doc)
    db.commit()
    return Response(status_code=204)
