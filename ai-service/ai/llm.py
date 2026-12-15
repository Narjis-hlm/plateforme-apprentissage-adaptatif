"""Couche d'abstraction du fournisseur LLM (Gemini). Aucun entraînement : appels d'un modèle existant.
Pour changer de fournisseur, il suffit de réécrire generate_text() et embed()."""
import math
import time

import httpx

from ai import config
from ai.errors import AppError


def _post(path: str, body: dict) -> httpx.Response:
    if not config.LLM_API_KEY:
        raise AppError(502, "llm_not_configured", "LLM_API_KEY manquante dans le fichier .env")
    url = f"{config.LLM_BASE_URL}/{path}"
    headers = {"x-goog-api-key": config.LLM_API_KEY, "Content-Type": "application/json"}
    for attempt in range(4):
        try:
            resp = httpx.post(url, headers=headers, json=body, timeout=config.LLM_TIMEOUT)
        except httpx.HTTPError:
            resp = None
        if resp is not None and resp.status_code not in (429, 500, 502, 503, 504):
            return resp
        time.sleep(3 * 2**attempt)  # quota ou panne temporaire : attente progressive
    raise AppError(502, "generation_failed", "API LLM indisponible ou quota dépassé")


def generate_text(prompt: str, temperature: float = 0.3) -> str:
    """Retourne la réponse du modèle (JSON demandé via responseMimeType)."""
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": temperature, "responseMimeType": "application/json"},
    }
    resp = _post(f"models/{config.LLM_MODEL}:generateContent", body)
    if resp.status_code != 200:
        raise AppError(502, "generation_failed", f"API LLM : erreur {resp.status_code}")
    try:
        parts = resp.json()["candidates"][0]["content"]["parts"]
        return "".join(p.get("text", "") for p in parts if not p.get("thought"))
    except (KeyError, IndexError, TypeError):
        raise AppError(502, "generation_failed", "Réponse vide ou bloquée de l'API LLM")


def _fit(values: list[float]) -> list[float]:
    """Ramène le vecteur à EMBED_DIM dimensions (troncature) et le normalise."""
    vec = values[: config.EMBED_DIM]
    if len(vec) < config.EMBED_DIM:
        raise AppError(502, "embedding_failed", "Embedding de dimension insuffisante")
    norm = math.sqrt(sum(x * x for x in vec)) or 1.0
    return [x / norm for x in vec]


def embed(texts: list[str], task: str = "RETRIEVAL_DOCUMENT") -> list[list[float]]:
    """Embeddings multilingues. task : RETRIEVAL_DOCUMENT (passages) ou RETRIEVAL_QUERY (requêtes)."""
    model = f"models/{config.EMBED_MODEL}"
    path = f"{model}:batchEmbedContents"
    vectors: list[list[float]] = []
    for i in range(0, len(texts), 100):
        batch = texts[i : i + 100]
        full = [
            {"model": model, "content": {"parts": [{"text": t}]}, "taskType": task, "outputDimensionality": config.EMBED_DIM}
            for t in batch
        ]
        resp = _post(path, {"requests": full})
        if resp.status_code == 400:  # champs optionnels refusés : nouvel essai minimal
            minimal = [{"model": model, "content": {"parts": [{"text": t}]}} for t in batch]
            resp = _post(path, {"requests": minimal})
        if resp.status_code != 200:
            raise AppError(502, "embedding_failed", f"API d'embeddings : erreur {resp.status_code}")
        vectors.extend(_fit(e["values"]) for e in resp.json()["embeddings"])
    return vectors
