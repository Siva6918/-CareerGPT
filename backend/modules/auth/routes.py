"""Authentication routes."""

from __future__ import annotations

import time
from collections import defaultdict, deque

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from pydantic import BaseModel, Field

from app.errors import api_error
from modules.auth.service import get_me, login_user, register_user

auth_bp = Blueprint("auth", __name__)

_AUTH_RATE_BUCKETS: dict[str, deque[float]] = defaultdict(deque)


def _check_auth_rate(key: str, limit: int = 30) -> bool:
    now = time.monotonic()
    q = _AUTH_RATE_BUCKETS[key]
    while q and now - q[0] > 60.0:
        q.popleft()
    if len(q) >= limit:
        return False
    q.append(now)
    return True


class RegisterSchema(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=5, max_length=200, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=6, max_length=128)
    roll_no: str | None = Field(default=None, max_length=40)


class LoginSchema(BaseModel):
    email: str = Field(min_length=5, max_length=200)
    password: str = Field(min_length=1, max_length=128)


@auth_bp.post("/register")
def register():
    if not _check_auth_rate(f"reg:{request.remote_addr or 'local'}"):
        return api_error("RATE_LIMITED", "Too many registration attempts. Wait a minute.", status=429)
    payload = RegisterSchema.model_validate(request.get_json(silent=True) or {})
    try:
        result = register_user(
            name=payload.name,
            email=payload.email,
            password=payload.password,
            roll_no=payload.roll_no,
        )
    except ValueError as exc:
        if str(exc) == "EMAIL_EXISTS":
            return api_error(
                "CONFLICT",
                "An account with this email already exists.",
                status=409,
                fields={"email": "already registered"},
            )
        raise
    return jsonify(result), 201


@auth_bp.post("/login")
def login():
    if not _check_auth_rate(f"login:{request.remote_addr or 'local'}"):
        return api_error("RATE_LIMITED", "Too many login attempts. Wait a minute.", status=429)
    payload = LoginSchema.model_validate(request.get_json(silent=True) or {})
    result = login_user(email=payload.email, password=payload.password)
    if not result:
        return api_error("UNAUTHORIZED", "Invalid email or password.", status=401)
    return jsonify(result), 200


@auth_bp.get("/me")
@jwt_required()
def me():
    user_id = get_jwt_identity()
    result = get_me(user_id)
    if not result:
        return api_error("UNAUTHORIZED", "User not found.", status=401)
    return jsonify(result), 200
