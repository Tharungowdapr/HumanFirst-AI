"""Domain-specific exceptions for HumanFirst AI."""
from __future__ import annotations


class HumanFirstBaseException(Exception):
    """Base exception for all application errors."""

    def __init__(self, message: str, detail: str | None = None, code: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.detail = detail
        self.code = code


class NotFoundError(HumanFirstBaseException):
    """Resource was not found."""


class UnauthorizedError(HumanFirstBaseException):
    """Authentication failed or missing."""


class ForbiddenError(HumanFirstBaseException):
    """Authenticated user lacks permission."""


class ValidationError(HumanFirstBaseException):
    """Input validation failed."""


class ConflictError(HumanFirstBaseException):
    """Resource conflict (e.g., duplicate)."""


class SimulationError(HumanFirstBaseException):
    """Simulation engine error."""


class AIInferenceError(HumanFirstBaseException):
    """AI model inference failure."""


class IntegrationError(HumanFirstBaseException):
    """External integration error."""


class RateLimitError(HumanFirstBaseException):
    """Rate limit exceeded."""
