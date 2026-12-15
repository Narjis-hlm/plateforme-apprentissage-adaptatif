import logging
import time
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, File, Form, Query, Response, UploadFile
from sqlalchemy.exc import IntegrityError

from ai import config, generation, llm, store
from ai.database import get_mongo, init_db
from ai.errors import AppError, register_error_handlers
from ai.pdf_ingest import chunk_pages, extract_pages
from ai.schemas import (
    Fiche,
    GenerateFicheRequest,
    GenerateQuizRequest,
    IngestResult,
    Level,
    Quiz,
    Resource,
)
from ai.generation import GenerationFailed

log = logging.getLogger("ai-service")


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="ai-service", version="0.1.0", lifespan=lifespan)
register_error_handlers(app)


def now():
    from datetime import datetime, timezone

    return datetime.now(timezone.utc)


def log_generation(type_: str, notion_id: int, valid: bool, retries: int, started: float, **extra) -> None:
    """Journal de génération (collection generation_logs) : sert à mesurer le critère « 90 % de format valide »."""
    try:
        get_mongo().generation_logs.insert_one(
            {
                "type": type_,
                "notion_id": notion_id,
                "valid_format": valid,
                "retries": retries,
                "duration_ms": int((time.perf_counter() - started) * 1000),
                "model": config.LLM_MODEL,
                "created_at": now(),
                **extra,
            }
        )
    except Exception as exc:  # le journal ne doit jamais bloquer la génération
        log.warning("generation_logs non enregistré : %s", exc)


def get_context(notion_id: int, k: int) -> tuple[dict, list[dict]]:
    """RAG : récupère la notion puis les k passages du module les plus proches de la notion."""
    notion = store.get_notion(notion_id)
    if notion is None:
        raise AppError(404, "notion_not_found", "Notion introuvable")
    query = notion["name"] + (". " + notion["description"] if notion.get("description") else "")
    query_vec = llm.embed([query], "RETRIEVAL_QUERY")[0]
    passages = store.search_chunks(notion["module_id"], query_vec, k)
    if not passages:
        raise AppError(404, "no_passages", "Aucun passage indexé pour cette notion")
    return notion, passages


@app.get("/health", tags=["Santé"], summary="Vérifier que le service répond")
def health():
    return {"status": "ok", "service": "ai-service"}


@app.post("/ingest", response_model=IngestResult, tags=["Ingestion"], summary="Indexer un document de cours")
def ingest(file: UploadFile = File(...), document_id: int = Form(...), module_id: int = Form(...)):
    data = file.file.read()
    if not data.startswith(b"%PDF"):
        raise AppError(422, "invalid_file", "Le fichier doit être un PDF")
    try:
        pages = extract_pages(data)
    except Exception:
        raise AppError(422, "invalid_pdf", "PDF illisible ou protégé")
    if not pages:  # PDF scanné sans texte
        return IngestResult(document_id=document_id, status="error", chunks_count=0, pages_count=0)
    chunks = chunk_pages(pages, config.CHUNK_SIZE, config.CHUNK_OVERLAP)
    vectors = llm.embed([c["content"] for c in chunks], "RETRIEVAL_DOCUMENT")
    try:
        store.save_chunks(document_id, chunks, vectors)
    except IntegrityError:
        raise AppError(422, "unknown_document", "document_id inconnu : le core-service doit d'abord l'enregistrer")
    return IngestResult(document_id=document_id, status="indexed", chunks_count=len(chunks), pages_count=len(pages))


@app.delete("/documents/{document_id}/chunks", status_code=204, tags=["Ingestion"], summary="Supprimer les passages indexés d'un document")
def delete_document_chunks(document_id: int):
    store.delete_chunks(document_id)
    return Response(status_code=204)


@app.post("/generate/quiz", response_model=Quiz, tags=["Génération"], summary="Générer un quiz (QCM) sur une notion")
def generate_quiz(body: GenerateQuizRequest):
    notion, passages = get_context(body.notion_id, config.TOP_K_QUIZ)
    started = time.perf_counter()
    try:
        result = generation.generate_quiz_questions(
            llm.generate_text, notion, passages, body.n_questions, body.difficulty, config.MAX_RETRIES
        )
    except GenerationFailed as exc:
        log_generation("quiz", body.notion_id, False, exc.retries, started,
                       questions_requested=body.n_questions, questions_valid=exc.valid, questions_invalid=exc.invalid)
        raise
    questions = result["questions"]
    inserted = get_mongo().quizzes.insert_one(
        {
            "notion_id": body.notion_id,
            "difficulty": body.difficulty,
            "created_at": now(),
            "questions": [q.model_dump() for q in questions],
        }
    )
    log_generation("quiz", body.notion_id, True, result["retries"], started,
                   questions_requested=body.n_questions, questions_valid=result["valid"], questions_invalid=result["invalid"])
    return Quiz(quiz_id=str(inserted.inserted_id), notion_id=body.notion_id, difficulty=body.difficulty, questions=questions)


@app.post("/generate/fiche", response_model=Fiche, tags=["Génération"], summary="Générer une fiche de révision (ou un résumé)")
def generate_fiche(body: GenerateFicheRequest):
    notion, passages = get_context(body.notion_id, config.TOP_K_FICHE)
    started = time.perf_counter()
    try:
        result = generation.generate_fiche_content(llm.generate_text, notion, passages, body.type, config.MAX_RETRIES)
    except GenerationFailed as exc:
        log_generation(body.type, body.notion_id, False, exc.retries, started)
        raise
    inserted = get_mongo().fiches.insert_one(
        {
            "notion_id": body.notion_id,
            "type": body.type,
            "content": result["content"].model_dump(exclude_none=True),
            "sources": [s.model_dump() for s in result["sources"]],
            "created_at": now(),
        }
    )
    log_generation(body.type, body.notion_id, True, result["retries"], started)
    return Fiche(
        fiche_id=str(inserted.inserted_id),
        notion_id=body.notion_id,
        type=body.type,
        content=result["content"],
        sources=result["sources"],
    )


@app.get("/recommend", response_model=list[Resource], response_model_exclude_none=True, tags=["Recommandation"],
         summary="Recommander des ressources pour une notion à lacunes")
def recommend(notion_id: int, level: Optional[Level] = None, k: int = Query(3, ge=1, le=10)):
    """Approche par contenu : similarité cosinus entre la notion et (a) les ressources de référence filtrées
    par niveau, (b) les extraits de cours indexés. Pour un extrait de cours, resource_id = id du passage."""
    notion = store.get_notion(notion_id)
    if notion is None:
        raise AppError(404, "notion_not_found", "Notion introuvable")
    query = notion["name"] + (". " + notion["description"] if notion.get("description") else "")
    query_vec = llm.embed([query], "RETRIEVAL_QUERY")[0]

    items = [
        Resource(
            resource_id=r["id"], notion_id=r["notion_id"], title=r["title"], url=r["url"], description=r["description"],
            level=r["level"], source_type=r["source_type"] or "admin_reference", score=_clamp(r["score"]),
        )
        for r in store.search_resources(query_vec, level, k)
    ]
    items += [
        Resource(
            resource_id=c["id"], notion_id=notion_id, title=f"{c['document']} (p. {c['page']})",
            description=c["content"][:300], level=level, source_type="course_extract", score=_clamp(c["score"]),
        )
        for c in store.search_chunks(notion["module_id"], query_vec, k)
    ]
    items.sort(key=lambda r: r.score, reverse=True)
    return items[:k]


def _clamp(score: float) -> float:
    return max(0.0, min(1.0, float(score)))
