"""Consistent, non-leaking JSON error responses."""
from __future__ import annotations

import logging

from fastapi import Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.core.exceptions import (
    AIInferenceError,
    ConflictError,
    ForbiddenError,
    HumanFirstBaseException,
    IntegrationError,
    NotFoundError,
    RateLimitError,
    SimulationError,
    UnauthorizedError,
    ValidationError,
)

logger = logging.getLogger(__name__)

_STATUS = {
    NotFoundError: status.HTTP_404_NOT_FOUND,
    UnauthorizedError: status.HTTP_401_UNAUTHORIZED,
    ForbiddenError: status.HTTP_403_FORBIDDEN,
    ValidationError: status.HTTP_422_UNPROCESSABLE_CONTENT,
    ConflictError: status.HTTP_409_CONFLICT,
    RateLimitError: status.HTTP_429_TOO_MANY_REQUESTS,
    SimulationError: status.HTTP_409_CONFLICT,
    AIInferenceError: status.HTTP_503_SERVICE_UNAVAILABLE,
    IntegrationError: status.HTTP_502_BAD_GATEWAY,
}


async def domain_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Handle all HumanFirst domain exceptions with a stable envelope."""
    code = getattr(exc, "code", None) or exc.__class__.__name__.lower().replace("error", "")
    status_code = _STATUS.get(type(exc), status.HTTP_400_BAD_REQUEST)
    body: dict[str, object] = {
        "error": {
            "code": code,
            "message": getattr(exc, "message", str(exc)),
            "path": request.url.path,
        }
    }
    detail = getattr(exc, "detail", None)
    if detail:
        body["error"]["detail"] = detail
    return JSONResponse(status_code=status_code, content=body)


async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "error": {
                "code": "validation_error",
                "message": "Request validation failed",
                "details": [
                    {"field": ".".join(str(x) for x in e.get("loc", [])), "message": e.get("msg", "invalid")}
                    for e in exc.errors()
                ][:20],
            }
        },
    )


async def unexpected_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Never expose stack traces to clients; log a correlation-ready error."""
    logger.exception("Unhandled error on %s %s", request.method, request.url.path, exc_info=exc)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"error": {"code": "internal_error", "message": "An unexpected error occurred"}},
    )


async def database_exception_handler(request: Request, exc: SQLAlchemyError) -> JSONResponse:
    logger.error("Database error on %s %s: %s (%s)", request.method, request.url.path, type(exc).__name__, str(getattr(exc, "orig", exc)))
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={"error": {"code": "database_error", "message": "Data service is temporarily unavailable"}},
    )


def register_error_handlers(app) -> None:
    for exc_type in (
        HumanFirstBaseException,
        NotFoundError,
        UnauthorizedError,
        ForbiddenError,
        ValidationError,
        ConflictError,
        RateLimitError,
        SimulationError,
        AIInferenceError,
        IntegrationError,
    ):
        app.add_exception_handler(exc_type, domain_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(SQLAlchemyError, database_exception_handler)
    app.add_exception_handler(Exception, unexpected_exception_handler)
