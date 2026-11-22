from fastapi import FastAPI

app = FastAPI(title="ai-service")


@app.get("/health")
def health():
    return {"status": "ok", "service": "ai-service"}