from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db_session, engine
from app.core.config import settings

router = APIRouter(prefix="/health", tags=["Health & Readiness"])

@router.get("", summary="System Health Status")
async def health_check():
    """Basic service health check."""
    return {
        "status": "HEALTHY",
        "version": "1.0.0",
        "environment": settings.ENVIRONMENT,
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
    except Exception as exc:
        return {
            "status": "UNAVAILABLE",
            "database": "postgresql",
            "connected": False,
            "detail": "Database connection refused or unavailable.",
        }
