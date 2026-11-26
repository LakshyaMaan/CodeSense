import uuid
from typing import Any, Dict, Optional
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, Field


class ProblemDetails(BaseModel):
    """RFC 9457 standardized problem details object."""
    type: str = Field(default="about:blank", description="URI reference identifying problem type")
    title: str = Field(description="Short human-readable summary of problem")
    status: int = Field(description="HTTP status code")
    detail: Optional[str] = Field(default=None, description="Human-readable explanation of specific occurrence")
    instance: Optional[str] = Field(default=None, description="URI reference identifying specific occurrence")
    invalid_params: Optional[list] = Field(default=None, description="Field validation errors if applicable")


class ProblemDetailsException(Exception):
    """Base application exception producing RFC 9457 Problem Details responses."""
    def __init__(
        self,
        status: int,
        title: str,
        detail: Optional[str] = None,
        type_: str = "about:blank",
        invalid_params: Optional[list] = None,
    ):
        self.status = status
        self.title = title
        self.detail = detail
        self.type_ = type_
        self.invalid_params = invalid_params
        super().__init__(detail or title)


class EntityNotFoundException(ProblemDetailsException):
    def __init__(self, entity_name: str, entity_id: Any):
        super().__init__(
            status=404,
            title="Resource Not Found",
            detail=f"{entity_name} with identifier '{entity_id}' was not found.",
            type_="https://codesense.dev/errors/not-found",
        )


class PayloadTooLargeException(ProblemDetailsException):
    def __init__(self, max_bytes: int, actual_bytes: int):
        super().__init__(
            status=413,
            title="Payload Too Large",
            detail=f"Submitted payload size ({actual_bytes} bytes) exceeds maximum permissible threshold ({max_bytes} bytes).",
            type_="https://codesense.dev/errors/payload-too-large",
        )


class LineLimitExceededException(ProblemDetailsException):
    def __init__(self, max_lines: int, actual_lines: int):
        super().__init__(
            status=422,
            title="Line Limit Exceeded",
            detail=f"Submitted code ({actual_lines} lines) exceeds maximum limit of {max_lines} lines.",
            type_="https://codesense.dev/errors/line-limit-exceeded",
        )


class InvalidHostException(ProblemDetailsException):
    def __init__(self, host: str):
        super().__init__(
            status=400,
            title="Invalid Host Header",
            detail=f"Host '{host}' is rejected by CodeSense DNS rebinding defense policy.",
            type_="https://codesense.dev/errors/invalid-host",
        )


class InvalidOriginException(ProblemDetailsException):
    def __init__(self, origin: str):
        super().__init__(
            status=403,
            title="Forbidden Origin",
            detail=f"Origin '{origin}' is not authorized to interact with local CodeSense API.",
            type_="https://codesense.dev/errors/forbidden-origin",
        )


class CSRFValidationException(ProblemDetailsException):
    def __init__(self, message: str = "CSRF verification failed for state-changing request"):
        super().__init__(
            status=403,
            title="CSRF Verification Failed",
            detail=message,
            type_="https://codesense.dev/errors/csrf-failed",
        )


class ValidationException(ProblemDetailsException):
    def __init__(self, detail: str):
        super().__init__(
            status=422,
            title="Validation Error",
            detail=detail,
            type_="https://codesense.dev/errors/validation-error",
        )


class ResourceNotFoundException(ProblemDetailsException):
    def __init__(self, detail: str):
        super().__init__(
            status=404,
            title="Resource Not Found",
            detail=detail,
            type_="https://codesense.dev/errors/not-found",
        )


def register_exception_handlers(app: FastAPI) -> None:
    """Registers global exception handlers enforcing RFC 9457 responses."""
    
    @app.exception_handler(ProblemDetailsException)
    async def problem_details_handler(request: Request, exc: ProblemDetailsException):
        problem = ProblemDetails(
            type=exc.type_,
            title=exc.title,
            status=exc.status,
            detail=exc.detail,
            instance=str(request.url),
            invalid_params=exc.invalid_params,
        )
        return JSONResponse(
            status_code=exc.status,
            content=problem.model_dump(exclude_none=True),
            media_type="application/problem+json",
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        invalid_params = []
        for err in exc.errors():
            invalid_params.append({
                "field": ".".join(str(loc) for loc in err["loc"]),
                "reason": err["msg"],
                "type": err["type"],
            })
        problem = ProblemDetails(
            type="https://codesense.dev/errors/validation-error",
            title="Request Validation Error",
            status=422,
            detail="One or more fields in the request body or parameters failed validation.",
            instance=str(request.url),
            invalid_params=invalid_params,
        )
        return JSONResponse(
            status_code=422,
            content=problem.model_dump(exclude_none=True),
            media_type="application/problem+json",
        )

    @app.exception_handler(Exception)
    async def generic_exception_handler(request: Request, exc: Exception):
        # Prevent internal paths or secrets from leaking to clients
        problem = ProblemDetails(
            type="https://codesense.dev/errors/internal-server-error",
            title="Internal Server Error",
            status=500,
            detail="An unexpected internal server error occurred. Please consult backend logs.",
            instance=str(request.url),
        )
        return JSONResponse(
            status_code=500,
            content=problem.model_dump(exclude_none=True),
            media_type="application/problem+json",
        )
