from fastapi import FastAPI

app = FastAPI(title="Knowledge Base API")


@app.get("/health")
def health_check() -> dict:
    return {"status": "ok"}
