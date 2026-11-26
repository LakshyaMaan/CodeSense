from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response, JSONResponse
from app.core.config import settings

class LocalSecurityMiddleware(BaseHTTPMiddleware):
    """Enforces Host header, Origin validation, and CSRF protection for local single-user security."""
    async def dispatch(self, request: Request, call_next) -> Response:
        # 1. Host Header Validation (Defends against DNS rebinding)
        raw_host = request.headers.get("host", "")
        host = raw_host.split(":")[0] if raw_host else ""
        if host and host not in settings.ALLOWED_HOSTS:
            return JSONResponse(
                status_code=400,
                content={
                    "type": "https://codesense.dev/errors/invalid-host",
                    "title": "Invalid Host Header",
                    "status": 400,
                    "detail": f"Host '{host}' is rejected by CodeSense DNS rebinding defense policy.",
                    "instance": str(request.url),
                },
                media_type="application/problem+json",
            )

        # 2. Origin Header Validation for Cross-Origin Browser Requests
        origin = request.headers.get("origin")
        if origin and origin not in settings.CORS_ORIGINS:
            return JSONResponse(
                status_code=403,
                content={
                    "type": "https://codesense.dev/errors/forbidden-origin",
                    "title": "Forbidden Origin",
                    "status": 403,
                    "detail": f"Origin '{origin}' is not authorized by local security configuration.",
                    "instance": str(request.url),
                },
                media_type="application/problem+json",
            )

        # 3. CSRF Verification for state-changing browser methods
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            sec_fetch_site = request.headers.get("sec-fetch-site")
            if sec_fetch_site == "cross-site":
                return JSONResponse(
                    status_code=403,
                    content={
                        "type": "https://codesense.dev/errors/csrf-failed",
                        "title": "CSRF Cross-Site Request Blocked",
                        "status": 403,
                        "detail": "Cross-site browser requests to state-changing endpoints are prohibited.",
                        "instance": str(request.url),
                    },
                    media_type="application/problem+json",
                )

        return await call_next(request)
