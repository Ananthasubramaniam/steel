from fastapi import APIRouter

from app.core.config import settings

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check() -> dict:
    """Lightweight liveness/readiness check for the API."""
    return {
        "status": "ok",
        "service": settings.app_name,
        "environment": settings.app_env,
    }
