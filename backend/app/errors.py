"""Standard API error helpers and handlers."""

from __future__ import annotations

from typing import Any

from flask import Flask, jsonify
from pydantic import ValidationError
from werkzeug.exceptions import HTTPException, RequestEntityTooLarge


def api_error(
    code: str,
    message: str,
    status: int = 400,
    fields: dict[str, str] | None = None,
):
    payload: dict[str, Any] = {
        "error": {
            "code": code,
            "message": message,
        }
    }
    if fields:
        payload["error"]["fields"] = fields
    return jsonify(payload), status


def pydantic_error_response(exc: ValidationError):
    fields: dict[str, str] = {}
    for err in exc.errors():
        loc = ".".join(str(part) for part in err.get("loc", [])) or "body"
        fields[loc] = err.get("msg", "Invalid value")
    return api_error(
        code="VALIDATION_ERROR",
        message="One or more fields failed validation.",
        status=400,
        fields=fields,
    )


def register_error_handlers(app: Flask) -> None:
    @app.errorhandler(ValidationError)
    def handle_pydantic_error(exc: ValidationError):
        return pydantic_error_response(exc)

    @app.errorhandler(RequestEntityTooLarge)
    def handle_file_too_large(_exc: RequestEntityTooLarge):
        max_mb = app.config.get("MAX_UPLOAD_MB", 5)
        return api_error(
            code="PAYLOAD_TOO_LARGE",
            message=f"Uploaded file exceeds the {max_mb} MB limit.",
            status=413,
            fields={"file": f"must be <= {max_mb} MB"},
        )

    @app.errorhandler(404)
    def handle_not_found(_exc):
        return api_error("NOT_FOUND", "Resource not found.", status=404)

    @app.errorhandler(405)
    def handle_method_not_allowed(_exc):
        return api_error("METHOD_NOT_ALLOWED", "Method not allowed.", status=405)

    @app.errorhandler(Exception)
    def handle_unexpected_error(exc: Exception):
        if isinstance(exc, HTTPException):
            return api_error("HTTP_ERROR", exc.description or "Request failed.", status=exc.code or 500)
        return api_error("INTERNAL_ERROR", "Something went wrong. Please try again.", status=500)
