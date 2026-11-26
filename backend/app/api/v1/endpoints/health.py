from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db_session
from app.core.config import settings
from app.services.ai.ollama_client import ollama_client

router = APIRouter(prefix="/health", tags=["Health & Readiness"])


@router.get("", summary="System Health Status")
async def health_check():
    """Basic service health check including local Ollama configuration status."""
    ollama_status = await ollama_client.check_health()
    return {
        "status": "HEALTHY",
        "version": "1.0.0",
        "environment": settings.ENVIRONMENT,
        "ollama": {
            "status": ollama_status["status"],
            "available": ollama_status["available"],
            "model": ollama_status["configured_model"],
        },
    }


@router.get("/db", summary="PostgreSQL Database Readiness")
async def database_readiness_check(session: AsyncSession = Depends(get_db_session)):
    """Verifies live PostgreSQL database connection via active query."""
    try:
        result = await session.execute(text("SELECT 1"))
        is_ready = bool(result.scalar() == 1)
        return {
            "status": "READY" if is_ready else "DEGRADED",
            "database": "postgresql",
            "connected": is_ready,
        }
    except Exception:
        return {
            "status": "UNAVAILABLE",
            "database": "postgresql",
            "connected": False,
            "detail": "Database connection refused or unavailable.",
        }


@router.get("/ollama", summary="Ollama Inference Engine Readiness")
async def ollama_readiness_check():
    """Verifies local Ollama HTTP service availability and configured Qwen2.5-Coder model."""
    return await ollama_client.check_health()
