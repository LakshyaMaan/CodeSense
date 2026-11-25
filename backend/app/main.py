from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.core.config import settings


def create_app() -> FastAPI:
    app = FastAPI(
        title="CodeSense API",
        description="Generative AI-Based Intelligent Code Review, Debugging and Explanation Assistant",
        version="1.0.0",
        docs_url="/docs" if settings.DEBUG else None,
        redoc_url="/redoc" if settings.DEBUG else None,
    )

    # Host Header Validation Middleware (Defends against DNS rebinding)
    @app.middleware("http")
    async def validate_host_header(request: Request, call_next):
        host = request.headers.get("host", "").split(":")[0]
        if host not in settings.ALLOWED_HOSTS:
            return JSONResponse(
                status_code=400,
                content={
                    "type": "https://codesense.dev/errors/invalid-host",
                    "title": "Invalid Host Header",
                    "status": 400,
                    "detail": f"Host '{host}' is not permitted by CodeSense security policy.",
                },
            )
        response: Response = await call_next(request)
        return response

    # CORS Configuration
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    @app.get("/health", tags=["System"])
    async def health_check():
        return {
            "status": "HEALTHY",
            "version": "1.0.0",
            "environment": settings.ENVIRONMENT,
        }

    return app


app = create_app()
