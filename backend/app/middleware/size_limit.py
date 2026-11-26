from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response, JSONResponse
from app.core.config import settings

MAX_PAYLOAD_BYTES = 65536  # 64 KB maximum submission payload

class PayloadSizeLimitMiddleware(BaseHTTPMiddleware):
    """Enforces the 64KB maximum payload threshold on all incoming request bodies."""
    async def dispatch(self, request: Request, call_next) -> Response:
        content_length = request.headers.get("content-length")
        if content_length:
            try:
                length = int(content_length)
                if length > MAX_PAYLOAD_BYTES:
                    return JSONResponse(
                        status_code=413,
                        content={
                            "type": "https://codesense.dev/errors/payload-too-large",
                            "title": "Payload Too Large",
                            "status": 413,
                            "detail": f"Payload size ({length} bytes) exceeds maximum permissible limit of {MAX_PAYLOAD_BYTES} bytes (64 KB).",
                            "instance": str(request.url),
                        },
                        media_type="application/problem+json",
                    )
            except ValueError:
                pass
        return await call_next(request)
