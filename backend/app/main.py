from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.core.logging import setup_logging, logger
from app.core.exceptions import register_exception_handlers
from app.middleware.correlation import CorrelationIdMiddleware
from app.middleware.size_limit import PayloadSizeLimitMiddleware
from app.middleware.security import LocalSecurityMiddleware
from app.api.v1.router import api_router
from app.services.ai.ollama_client import ollama_client


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    logger.info("Initializing CodeSense Backend (Option A: Single-User Local Engine)...")
    logger.info(f"Allowed Hosts: {settings.ALLOWED_HOSTS} | CORS Origins: {settings.CORS_ORIGINS}")
    yield
    await ollama_client.close()
    logger.info("CodeSense Backend shutdown complete.")


def create_app() -> FastAPI:
    app = FastAPI(
        title="CodeSense API",
        description="Generative AI-Based Intelligent Code Review, Debugging and Explanation Assistant",
        version="1.0.0",
        docs_url="/docs" if settings.DEBUG else None,
        redoc_url="/redoc" if settings.DEBUG else None,
        lifespan=lifespan,
    )

    # 1. Register RFC 9457 Global Exception Handlers
    register_exception_handlers(app)

    # 2. Register Middleware (Order matters: Execution is outer -> inner)
    app.add_middleware(CorrelationIdMiddleware)
    app.add_middleware(PayloadSizeLimitMiddleware)
    app.add_middleware(LocalSecurityMiddleware)

    # 3. CORS Configuration
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    # 4. Include Versioned API Routes
    app.include_router(api_router)

    # 5. Top-level convenience health route
    @app.get("/health", tags=["System"])
    async def top_level_health():
        return {
            "status": "HEALTHY",
            "version": "1.0.0",
            "environment": settings.ENVIRONMENT,
        }

    return app


app = create_app()
