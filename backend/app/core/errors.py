"""Domain errors and their single mapping to HTTP responses."""

from flask import Flask, Response, jsonify
from pydantic import ValidationError


class DomainError(Exception):
    """A business error with a stable snake_case code."""

    status = 400

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        # Extra numeric fields of the documented error body, e.g. attemptsRemaining.
        self.extra: dict[str, int] = {}


class NotAuthenticatedError(DomainError):
    status = 401


class PermissionDeniedError(DomainError):
    status = 403


class NotFoundError(DomainError):
    status = 404


class ConflictError(DomainError):
    status = 409


class UnprocessableError(DomainError):
    status = 422


class ServiceUnavailableError(DomainError):
    """An outside service the request needs (such as email) is down."""

    status = 503


class TooManyRequestsError(DomainError):
    """Rate limit hit; the client may retry after `retry_after` seconds."""

    status = 429

    def __init__(self, code: str, message: str, retry_after: int) -> None:
        super().__init__(code, message)
        self.retry_after = retry_after


type ErrorLocation = list[str | int]


class RequestValidationError(Exception):
    """Request input (body, query or path) failed validation."""

    def __init__(self, detail: list[dict[str, ErrorLocation | str]]) -> None:
        super().__init__("Request validation failed")
        self.detail = detail

    @classmethod
    def from_pydantic(
        cls, location: str, error: ValidationError
    ) -> "RequestValidationError":
        """Report pydantic errors with `location` prefixed to each `loc`."""
        return cls(
            [
                {"loc": [location, *item["loc"]], "msg": item["msg"]}
                for item in error.errors()
            ]
        )


def register_error_handlers(app: Flask) -> None:
    """Map domain and validation errors to the documented JSON shapes."""

    @app.errorhandler(DomainError)
    def _domain(error: DomainError) -> tuple[Response, int]:
        return jsonify(
            detail={"code": error.code, "message": error.message, **error.extra}
        ), error.status

    @app.errorhandler(TooManyRequestsError)
    def _rate_limited(error: TooManyRequestsError) -> tuple[Response, int]:
        response, status = _domain(error)
        response.headers["Retry-After"] = str(error.retry_after)
        return response, status

    @app.errorhandler(413)
    def _too_large(_: Exception) -> tuple[Response, int]:
        return jsonify(
            detail={"code": "payload_too_large", "message": "Upload is too large"}
        ), 413

    @app.errorhandler(RequestValidationError)
    def _validation(error: RequestValidationError) -> tuple[Response, int]:
        return jsonify(detail=error.detail), 422
