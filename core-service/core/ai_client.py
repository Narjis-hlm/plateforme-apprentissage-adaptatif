"""Client REST vers l'ai-service."""
import httpx

from core import config
from core.errors import AppError


def _call(method: str, path: str, code: str = "generation_failed", **kwargs) -> httpx.Response:
    try:
        resp = httpx.request(method, f"{config.AI_SERVICE_URL}{path}", timeout=config.AI_TIMEOUT, **kwargs)
    except httpx.HTTPError:
        raise AppError(502, code, "L'ai-service est indisponible")
    if resp.status_code >= 400:
        try:
            message = resp.json().get("message")
        except Exception:
            message = None
        raise AppError(502, code, message or f"Erreur de l'ai-service ({resp.status_code})")
    return resp


def generate_quiz(notion_id: int, n_questions: int, difficulty: str) -> dict:
    body = {"notion_id": notion_id, "n_questions": n_questions, "difficulty": difficulty}
    return _call("POST", "/generate/quiz", json=body).json()


def generate_fiche(notion_id: int, type_: str) -> dict:
    return _call("POST", "/generate/fiche", json={"notion_id": notion_id, "type": type_}).json()


def ingest_document(content: bytes, filename: str, document_id: int, module_id: int) -> dict:
    files = {"file": (filename, content, "application/pdf")}
    data = {"document_id": str(document_id), "module_id": str(module_id)}
    return _call("POST", "/ingest", code="ingestion_failed", files=files, data=data).json()


def delete_chunks(document_id: int) -> None:
    _call("DELETE", f"/documents/{document_id}/chunks", code="ai_service_error")


def recommend(notion_id: int, level: str, k: int = 3) -> list[dict]:
    params = {"notion_id": notion_id, "level": level, "k": k}
    return _call("GET", "/recommend", code="recommendation_failed", params=params).json()
