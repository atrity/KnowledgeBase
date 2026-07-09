from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import get_settings
from app.api.auth import router as auth_router
from app.api.pages import router as pages_router
from app.api.review import router as review_router
from app.api.admin import router as admin_router
from app.api.uploads import router as uploads_router
from app.api.admin_reports import router as admin_reports_router
from app.api.settings import router as settings_router

app = FastAPI(title="Knowledge Base API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(auth_router)
app.include_router(pages_router)
app.include_router(review_router)
app.include_router(admin_router)
app.include_router(uploads_router)
app.include_router(admin_reports_router)
app.include_router(settings_router)


@app.get("/health")
def health_check() -> dict:
    return {"status": "ok"}
