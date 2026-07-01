from fastapi import APIRouter
from sqlalchemy import text
from datetime import datetime

from app.core.config import settings
from app.db.session import AsyncSessionLocal
from app.repositories.model_repository import ModelRepository

router = APIRouter(tags=["health"])


@router.get("/health")
async def healthcheck():
    db_status = "ok"
    db_error = None

    try:
        async with AsyncSessionLocal() as session:
            await session.execute(text("SELECT 1"))
    except Exception as e:
        db_status = "error"
        db_error = str(e)

    model_repo = ModelRepository()
    model_ready = model_repo.exists()

    return {
        "status": "ok" if db_status == "ok" else "degraded",
        "version": settings.app_version,
        "environment": settings.environment,
        "timestamp": datetime.utcnow().isoformat(),
        "checks": {
            "database": {
                "status": db_status,
                "error": db_error
            },
            "model": {
                "status": "ready" if model_ready else "not_ready"
            }
        }
    }


@router.get("/health/ready")
async def readiness_check():
    db_status = "ok"

    try:
        async with AsyncSessionLocal() as session:
            await session.execute(text("SELECT 1"))
    except Exception:
        db_status = "error"

    return {
        "status": "ready" if db_status == "ok" else "not_ready"
    }


@router.get("/health/live")
async def liveness_check():
    return {"status": "alive"}