"""Domain errors translated to the consistent API error format."""

from typing import Any


class AppError(Exception):
    status_code = 400
    code = "bad_request"

    def __init__(self, message: str, *, details: Any = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details


class NotFound(AppError):
    status_code = 404
    code = "not_found"


class Conflict(AppError):
    status_code = 409
    code = "conflict"


class ValidationFailed(AppError):
    status_code = 422
    code = "validation_error"


class Unauthorized(AppError):
    status_code = 401
    code = "unauthorized"


class TooManyRequests(AppError):
    status_code = 429
    code = "too_many_requests"


class BadGateway(AppError):
    """An external service the request depends on failed."""

    status_code = 502
    code = "bad_gateway"


class ServiceUnavailable(AppError):
    """The feature is not configured on this server."""

    status_code = 503
    code = "service_unavailable"
