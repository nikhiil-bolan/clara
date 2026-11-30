from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.health import router as health_router
from app.api.auth import router as auth_router
from app.api.documents import router as documents_router
from app.api.processing import router as processing_router
from app.api.models import router as models_router
from app.core.config import settings

app = FastAPI(
    title=settings.app_name,
    version="0.6.0",
    description="CLARA API with authentication, document management, queued processing and a self-hosted model gateway adapter.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(health_router)
app.include_router(auth_router)
app.include_router(documents_router)
app.include_router(processing_router)
app.include_router(models_router)


@app.get("/", tags=["default"])
def root():
    return {"name": "CLARA API", "status": "running", "version": "0.6.0"}


@app.get("/health", tags=["System"])
def liveness():
    # Liveness only: this endpoint confirms the API process is responding.
    return {"status": "ok", "service": "clara-api"}


@app.get("/api/v1/system/info", tags=["System"])
def system_info():
    return {
        "application": "CLARA",
        "environment": settings.environment,
        "ai_inference": "not_configured",
        "features": ["ai_detector", "ai_remover", "human_language_rewrite"],
    }
