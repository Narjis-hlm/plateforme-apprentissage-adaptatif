"""Configuration lue depuis les variables d'environnement (fichier .env, jamais dans le dépôt)."""
import os
from urllib.parse import quote_plus

POSTGRES_USER = os.getenv("POSTGRES_USER", "postgres")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD", "postgres")
POSTGRES_DB = os.getenv("POSTGRES_DB", "postgres")
POSTGRES_HOST = os.getenv("POSTGRES_HOST", "postgres")
POSTGRES_PORT = os.getenv("POSTGRES_PORT", "5432")

DATABASE_URL = os.getenv("DATABASE_URL") or (
    f"postgresql+psycopg2://{quote_plus(POSTGRES_USER)}:{quote_plus(POSTGRES_PASSWORD)}"
    f"@{POSTGRES_HOST}:{POSTGRES_PORT}/{POSTGRES_DB}"
)

MONGO_URI = os.getenv("MONGO_URI", "mongodb://mongo:27017")
MONGO_DB = os.getenv("MONGO_DB", "adaptive_learning")

JWT_SECRET = os.getenv("JWT_SECRET", "change-me-en-dev-seulement")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "480"))

AI_SERVICE_URL = os.getenv("AI_SERVICE_URL", "http://ai-service:8001").rstrip("/")
AI_TIMEOUT = float(os.getenv("AI_TIMEOUT", "120"))

GAP_THRESHOLD = float(os.getenv("GAP_THRESHOLD", "0.5"))
MASTERED_THRESHOLD = float(os.getenv("MASTERED_THRESHOLD", "0.8"))
RECENCY_DECAY = float(os.getenv("RECENCY_DECAY", "0.7"))
UPLOAD_DIR = os.getenv("UPLOAD_DIR", "/data/uploads")
