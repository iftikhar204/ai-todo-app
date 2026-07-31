"""Domain-level exceptions and the handlers that map them to HTTP responses.

Services raise these plain exceptions; they know nothing about HTTP. The API
layer registers handlers that translate them into clean JSON with the right
status code — so a missing todo is a 404, a bad argument is a 422, and an
unexpected error is a logged 500 (never a raw stack trace to the client).
"""

from __future__ import annotations

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.logging import get_logger

logger = get_logger(__name__)


class AppError(Exception):
    """Base class for expected, handled application errors."""

    status_code: int = status.HTTP_400_BAD_REQUEST
    code: str = "app_error"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class NotFoundError(AppError):
    status_code = status.HTTP_404_NOT_FOUND
    code = "not_found"


class ValidationError(AppError):
    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    code = "validation_error"


class AIUnavailableError(AppError):
    """Raised when a generation feature is requested but AI is not configured
    (missing/invalid Groq key) or an embedding model cannot be loaded."""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    code = "ai_unavailable"


class RateLimitedError(AppError):
    """The upstream LLM provider returned a rate-limit error."""

    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    code = "rate_limited"


class UpstreamTimeoutError(AppError):
    """The upstream LLM provider timed out."""

    status_code = status.HTTP_504_GATEWAY_TIMEOUT
    code = "upstream_timeout"


class UpstreamError(AppError):
    """The upstream LLM provider returned an unexpected error."""

    status_code = status.HTTP_502_BAD_GATEWAY
    code = "upstream_error"


def _error_body(code: str, message: str) -> dict:
    return {"error": {"code": code, "message": message}}


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def _handle_request_validation(
        _: Request, exc: RequestValidationError
    ) -> JSONResponse:
        errors = exc.errors()
        first_error = errors[0] if errors else {}
        location = first_error.get("loc", [])
        field = location[-1] if location else None
        message = first_error.get("msg", "Invalid request data.")
        if field:
            message = f"{field}: {message}"
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=_error_body("validation_error", message),
        )

    @app.exception_handler(AppError)
    async def _handle_app_error(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_body(exc.code, exc.message),
        )

    @app.exception_handler(Exception)
    async def _handle_unexpected(_: Request, exc: Exception) -> JSONResponse:
        # Anything unhandled is a bug: log it, return a clean 500.
        logger.exception("Unhandled error: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_body("internal_error", "An unexpected error occurred."),
        )
