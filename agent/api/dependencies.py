"""FastAPI dependencies: runtime lookup, session auth and CSRF validation."""
from __future__ import annotations

import hashlib
import hmac
from datetime import datetime, timezone
from typing import Any

from fastapi import Header, Request

from ..errors import ErrorCode, OrbitError
from ..utils import parse_iso

SESSION_COOKIE = "orbit_session"
CSRF_COOKIE = "orbit_csrf"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def hash_session_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def get_rt(request: Request) -> Any:
    rt = getattr(request.app.state, "rt", None)
    if rt is None:
        raise OrbitError(ErrorCode.INTERNAL_ERROR, "Orbit runtime is not initialized.", status_code=503)
    return rt


def get_current_user(
    request: Request,
    x_csrf_token: str | None = Header(default=None, alias="X-CSRF-Token"),
) -> dict[str, Any]:
    rt = get_rt(request)
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise OrbitError(ErrorCode.UNAUTHORIZED, "Authentication required.")
    session = rt.repo.get_session(hash_session_token(token))
    if not session:
        raise OrbitError(ErrorCode.UNAUTHORIZED, "Authentication required.")
    try:
        expires = parse_iso(session["expires_at"])
        if expires <= datetime.now(timezone.utc):
            rt.repo.delete_session(session["session_id"])
            raise OrbitError(ErrorCode.UNAUTHORIZED, "Your session has expired. Please sign in again.")
    except OrbitError:
        raise
    except Exception:
        rt.repo.delete_session(session["session_id"])
        raise OrbitError(ErrorCode.UNAUTHORIZED, "Authentication required.")
    if request.method.upper() not in SAFE_METHODS:
        if not x_csrf_token or not hmac.compare_digest(x_csrf_token, session["csrf_token"]):
            raise OrbitError(ErrorCode.CSRF_FAILED, "Missing or invalid CSRF token.")
    return {
        "id": session["user_id"],
        "email": session["email"],
        "display_name": session.get("display_name"),
        "created_at": session["created_at"],
        "session_id": session["session_id"],
        "csrf_token": session["csrf_token"],
    }


def require_owned_task(rt: Any, user_id: str, task_id: str) -> dict[str, Any]:
    task = rt.repo.get_task_for_user(user_id, task_id)
    if task is None:
        raise OrbitError(ErrorCode.NOT_FOUND, "Task not found.")
    return task
