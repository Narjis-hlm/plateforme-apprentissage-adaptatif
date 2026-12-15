import logging
import time

from pymongo import MongoClient
from sqlalchemy import create_engine, text

from ai import config

log = logging.getLogger("ai-service")

engine = create_engine(config.DATABASE_URL, pool_pre_ping=True)
_mongo_client = MongoClient(config.MONGO_URI, tz_aware=True, serverSelectionTimeoutMS=5000)


def get_mongo():
    return _mongo_client[config.MONGO_DB]


def init_db(retries: int = 60, delay: float = 2.0) -> None:
    """Active pgvector, crée la table chunks et la colonne resources.embedding.
    Attend que le core-service ait créé documents, notions et resources."""
    for attempt in range(1, retries + 1):
        try:
            with engine.begin() as conn:
                conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
                for table in ("documents", "notions", "resources"):
                    if conn.execute(text("SELECT to_regclass(:t)"), {"t": f"public.{table}"}).scalar() is None:
                        raise RuntimeError(f"table {table} absente (le core-service doit démarrer d'abord)")
                conn.execute(text(
                    "CREATE TABLE IF NOT EXISTS chunks ("
                    "id SERIAL PRIMARY KEY, "
                    "document_id INT NOT NULL REFERENCES documents(id) ON DELETE CASCADE, "
                    "notion_id INT REFERENCES notions(id) ON DELETE SET NULL, "
                    "page INT NOT NULL, content TEXT NOT NULL, "
                    f"embedding vector({config.EMBED_DIM}))"
                ))
                conn.execute(text(f"ALTER TABLE resources ADD COLUMN IF NOT EXISTS embedding vector({config.EMBED_DIM})"))
                conn.execute(text("CREATE INDEX IF NOT EXISTS chunks_document_idx ON chunks (document_id)"))
                conn.execute(text(
                    "CREATE INDEX IF NOT EXISTS chunks_embedding_idx ON chunks USING hnsw (embedding vector_cosine_ops)"
                ))
            return
        except Exception as exc:
            log.warning("Initialisation PostgreSQL (%s/%s) : %s", attempt, retries, exc)
            if attempt == retries:
                raise
            time.sleep(delay)
