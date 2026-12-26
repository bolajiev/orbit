"""Authentication routes: register, login, logout, current user."""
from __future__ import annotations

import re
import secrets
from datetime import timedelta
from typing import Any

import bcrypt
from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field, field_validator

from ...errors import ErrorCode, OrbitError
from ...utils import iso, utcnow
from ..dependencies import CSRF_COOKIE, SESSION_COOKIE, get_current_user, get_rt, hash_session_token

router = APIRouter(prefix="/api/auth", tags=["auth"])

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=8, max_length=72)
    display_name: str | None = Field(default=None, max_length=80)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        v = v.strip().lower()
        if not EMAIL_RE.match(v):
            raise ValueError("enter a valid email address")
        return v

    @field_validator("password")
    @classmethod
    def _password_bytes(cls, v: str) -> str:
        if len(v.encode("utf-8")) > 72:
            raise ValueError("password must be at most 72 UTF-8 bytes")
        return v


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=72)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        return v.strip().lower()

    @field_validator("password")
    @classmethod
    def _password_bytes(cls, v: str) -> str:
        if len(v.encode("utf-8")) > 72:
            raise ValueError("password must be at most 72 UTF-8 bytes")
        return v


def public_user(user: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": user["id"],
        "email": user["email"],
        "display_name": user.get("display_name"),
        "created_at": user["created_at"],
    }


def hash_password(password: str) -> str:
    encoded = password.encode("utf-8")
    if len(encoded) > 72:
        raise ValueError("password must be at most 72 UTF-8 bytes")
    return bcrypt.hashpw(encoded, bcrypt.gensalt(rounds=12)).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def issue_session(rt: Any, response: Response, user_id: str) -> str:
    token = secrets.token_urlsafe(32)
    session_id = hash_session_token(token)
    csrf_token = secrets.token_urlsafe(24)
    rt.repo.purge_expired_sessions()
    expires = utcnow() + timedelta(hours=int(rt.settings.session_ttl_hours))
    rt.repo.create_session(session_id, user_id, csrf_token, iso(expires))
    max_age = int(rt.settings.session_ttl_hours * 3600)
    secure = bool(rt.settings.cookie_secure)
    response.set_cookie(
        key=SESSION_COOKIE,
        value=token,
        max_age=max_age,
        httponly=True,
        samesite="lax",
        secure=secure,
        path="/",
    )
    response.set_cookie(
        key=CSRF_COOKIE,
        value=csrf_token,
        max_age=max_age,
        httponly=False,
        samesite="lax",
        secure=secure,
        path="/",
    )
    return csrf_token


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, response: Response, request: Request) -> dict[str, Any]:
    rt = get_rt(request)
    email = payload.email.strip().lower()
    if rt.repo.get_user_by_email(email):
        raise OrbitError(ErrorCode.CONFLICT, "An account with that email already exists.")
    user = rt.repo.create_user(
        email, hash_password(payload.password), (payload.display_name or "").strip() or None
    )
    csrf = issue_session(rt, response, user["id"])
    return {"user": public_user(user), "csrf_token": csrf}


@router.post("/login")
async def login(payload: LoginRequest, response: Response, request: Request) -> dict[str, Any]:
    rt = get_rt(request)
    user = rt.repo.get_user_by_email(payload.email.strip().lower())
    if not user or not verify_password(payload.password, user["password_hash"]):
        raise OrbitError(ErrorCode.UNAUTHORIZED, "Invalid email or password.")
    csrf = issue_session(rt, response, user["id"])
    return {"user": public_user(user), "csrf_token": csrf}


@router.post("/logout")
async def logout(
    response: Response,
    request: Request,
    current: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    rt = get_rt(request)
    rt.repo.delete_session(current["session_id"])
    response.delete_cookie(SESSION_COOKIE, path="/")
    response.delete_cookie(CSRF_COOKIE, path="/")
    return {"ok": True}


@router.get("/me")
async def me(
    request: Request, current: dict[str, Any] = Depends(get_current_user)
) -> dict[str, Any]:
    return {"user": public_user(current), "csrf_token": current["csrf_token"]}
