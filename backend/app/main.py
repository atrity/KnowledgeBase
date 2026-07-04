from fastapi import FastAPI
from app.api.auth import router as auth_router
from app.api.pages import router as pages_router

app = FastAPI(title="Knowledge Base API")
app.include_router(auth_router)
app.include_router(pages_router)


@app.get("/health")
def health_check() -> dict:
    return {"status": "ok"}
