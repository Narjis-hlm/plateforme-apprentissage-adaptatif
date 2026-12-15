"""Accès PostgreSQL / pgvector : passages, notions, ressources."""
from sqlalchemy import text

from ai.database import engine


def vec(values: list[float]) -> str:
    return "[" + ",".join(f"{x:.7g}" for x in values) + "]"


def save_chunks(document_id: int, chunks: list[dict], vectors: list[list[float]]) -> None:
    """Remplace les passages d'un document (réindexation idempotente)."""
    rows = [
        {"d": document_id, "p": c["page"], "c": c["content"], "e": vec(v)} for c, v in zip(chunks, vectors)
    ]
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM chunks WHERE document_id = :d"), {"d": document_id})
        conn.execute(
            text("INSERT INTO chunks (document_id, page, content, embedding) VALUES (:d, :p, :c, CAST(:e AS vector))"),
            rows,
        )


def delete_chunks(document_id: int) -> None:
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM chunks WHERE document_id = :d"), {"d": document_id})


def get_notion(notion_id: int) -> dict | None:
    with engine.connect() as conn:
        row = conn.execute(
            text("SELECT id, module_id, name, description FROM notions WHERE id = :n"), {"n": notion_id}
        ).mappings().first()
    return dict(row) if row else None


def search_chunks(module_id: int, query_vec: list[float], k: int) -> list[dict]:
    """Les k passages du module les plus proches (similarité cosinus)."""
    sql = text(
        "SELECT c.id, c.page, c.content, d.filename AS document, "
        "1 - (c.embedding <=> CAST(:q AS vector)) AS score "
        "FROM chunks c JOIN documents d ON d.id = c.document_id "
        "WHERE d.module_id = :m AND c.embedding IS NOT NULL "
        "ORDER BY c.embedding <=> CAST(:q AS vector) LIMIT :k"
    )
    with engine.connect() as conn:
        return [dict(r) for r in conn.execute(sql, {"q": vec(query_vec), "m": module_id, "k": k}).mappings()]


def search_resources(query_vec: list[float], level: str | None, k: int) -> list[dict]:
    """Ressources de référence (ajoutées par l'administrateur), filtrées par niveau."""
    sql = text(
        "SELECT id, notion_id, title, url, description, level, source_type, "
        "1 - (embedding <=> CAST(:q AS vector)) AS score "
        "FROM resources "
        "WHERE embedding IS NOT NULL "
        "AND (CAST(:lvl AS text) IS NULL OR level IS NULL OR level = CAST(:lvl AS text)) "
        "ORDER BY embedding <=> CAST(:q AS vector) LIMIT :k"
    )
    with engine.connect() as conn:
        return [dict(r) for r in conn.execute(sql, {"q": vec(query_vec), "lvl": level, "k": k}).mappings()]
