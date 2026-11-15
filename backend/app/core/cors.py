"""Credentialed CORS for the single browser origin the environment allows."""

from flask import Flask, Response, request


def register_cors(app: Flask, allowed_origin: str) -> None:
    """Add CORS headers to every response sent to `allowed_origin`, and only to it."""

    @app.after_request
    def _cors(response: Response) -> Response:
        response.vary.add("Origin")
        if request.headers.get("Origin") == allowed_origin:
            response.headers["Access-Control-Allow-Origin"] = allowed_origin
            response.headers["Access-Control-Allow-Credentials"] = "true"
        return response
