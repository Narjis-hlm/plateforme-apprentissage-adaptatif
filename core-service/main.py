import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI

from core.database import Base, engine, get_mongo
from core.errors import register_error_handlers
from core.routers import auth, catalog, documents, fiches, progress, quizzes
import core.models  # noqa: F401
from sqlalchemy import text

log = logging.getLogger("core-service")


def init_databases(retries: int = 30, delay: float = 2.0) -> None:
    """Crée les tables PostgreSQL (en attendant que la base démarre) et les index MongoDB."""
    for attempt in range(1, retries + 1):
        try:
            Base.metadata.create_all(engine)
            if engine.dialect.name == "postgresql":
                with engine.begin() as conn:
                    conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS teaching_module VARCHAR(200)"))
            break
        except Exception as exc:
            log.warning("PostgreSQL indisponible (%s/%s) : %s", attempt, retries, exc.__class__.__name__)
            if attempt == retries:
                raise
            time.sleep(delay)
    try:
        mongo = get_mongo()
        mongo.attempts.create_index([("user_id", 1), ("notion_id", 1), ("created_at", -1)])
        mongo.events.create_index([("user_id", 1), ("type", 1), ("timestamp", -1)])
    except Exception as exc:
        log.warning("Index MongoDB non créés : %s", exc)


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_databases()
    yield


app = FastAPI(title="core-service", version="0.1.0", lifespan=lifespan)
register_error_handlers(app)


@app.get("/health", tags=["Santé"], summary="Vérifier que le service répond")
def health():
    return {"status": "ok", "service": "core-service"}


for r in (auth.router, catalog.router, documents.router, quizzes.router, fiches.router, progress.router):
    app.include_router(r)
