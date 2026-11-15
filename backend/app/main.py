"""Flask application factory."""

from flask import Flask


def create_app() -> Flask:
    """Build the TailorAI Flask application."""
    return Flask(__name__)
