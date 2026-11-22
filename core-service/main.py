from fastapi import FastAPI

app = FastAPI(title="core-service")


@app.get("/health")
def health():
    return {"status": "ok", "service": "core-service"}