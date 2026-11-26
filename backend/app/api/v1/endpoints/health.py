import asyncio
import time
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db_session
from app.core.config import settings
from app.services.ai.ollama_client import ollama_client

router = APIRouter(prefix="/health", tags=["Health & Readiness"])


async def _check_docker_status() -> dict:
    t0 = time.monotonic()
    try:
        proc = await asyncio.create_subprocess_exec(
            "docker", "image", "inspect", settings.DOCKER_RUNNER_IMAGE,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.PIPE,
        )
        _, err = await asyncio.wait_for(proc.communicate(), timeout=3.0)
        lat = round((time.monotonic() - t0) * 1000, 2)
        if proc.returncode == 0:
            return {
                "status": "UP",
                "runner_image": settings.DOCKER_RUNNER_IMAGE,
                "latency_ms": lat,
            }
        return {
            "status": "DEGRADED",
            "runner_image": settings.DOCKER_RUNNER_IMAGE,
            "latency_ms": lat,
            "detail": err.decode("utf-8", errors="replace").strip() or "Runner image missing",
        }
    except Exception as exc:
        return {
            "status": "UNAVAILABLE",
            "runner_image": settings.DOCKER_RUNNER_IMAGE,
            "latency_ms": round((time.monotonic() - t0) * 1000, 2),
            "detail": str(exc),
        }


@router.get("", summary="System Health Status")
async def health_check(session: AsyncSession = Depends(get_db_session)):
    """Comprehensive service health check across PostgreSQL, Docker, and local Ollama."""
    db_t0 = time.monotonic()
    db_ok = False
    try:
        res = await session.execute(text("SELECT 1"))
        db_ok = bool(res.scalar() == 1)
    except Exception:
        db_ok = False
    db_lat = round((time.monotonic() - db_t0) * 1000, 2)

    docker_status, ollama_status = await asyncio.gather(
        _check_docker_status(),
        ollama_client.check_health(),
    )

    return {
        "status": "HEALTHY",
        "version": "1.0.0",
        "environment": settings.ENVIRONMENT,
        "ollama": {
            "status": ollama_status["status"],
            "available": ollama_status["available"],
            "model": ollama_status["configured_model"],
        },
        "dependencies": {
            "database": {
                "status": "UP" if db_ok else "DOWN",
                "latency_ms": db_lat,
            },
            "docker": docker_status,
            "ollama": {
                "status": "UP" if ollama_status["available"] else ollama_status["status"],
                "available": ollama_status["available"],
                "model": ollama_status["configured_model"],
                "detail": ollama_status.get("detail", ""),
            },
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
