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


class NotAuthenticatedError(DomainError):
    status = 401


class PermissionDeniedError(DomainError):
    status = 403


class NotFoundError(DomainError):
    status = 404


class ConflictError(DomainError):
    status = 409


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
            detail={"code": error.code, "message": error.message}
        ), error.status

    @app.errorhandler(RequestValidationError)
    def _validation(error: RequestValidationError) -> tuple[Response, int]:
        return jsonify(detail=error.detail), 422
