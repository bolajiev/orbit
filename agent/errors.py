"""Standardized Orbit errors and error codes."""
from __future__ import annotations

from enum import Enum
from typing import Any, Optional


class ErrorCode(str, Enum):
    # Required competition error categories
    MODEL_TIMEOUT = "MODEL_TIMEOUT"
    MODEL_UNAVAILABLE = "MODEL_UNAVAILABLE"
    MODEL_INVALID_OUTPUT = "MODEL_INVALID_OUTPUT"
    CONNECTOR_UNAVAILABLE = "CONNECTOR_UNAVAILABLE"
    CONNECTOR_PERMISSION_DENIED = "CONNECTOR_PERMISSION_DENIED"
    TOOL_ARGUMENT_INVALID = "TOOL_ARGUMENT_INVALID"
    TOOL_TIMEOUT = "TOOL_TIMEOUT"
    APPROVAL_REQUIRED = "APPROVAL_REQUIRED"
    APPROVAL_REJECTED = "APPROVAL_REJECTED"
    TASK_LIMIT_REACHED = "TASK_LIMIT_REACHED"
    ARTIFACT_WRITE_FAILED = "ARTIFACT_WRITE_FAILED"
    DATABASE_ERROR = "DATABASE_ERROR"
    TASK_CANCELLED = "TASK_CANCELLED"

    # Supporting API / runtime categories
    VALIDATION_ERROR = "VALIDATION_ERROR"
    UNAUTHORIZED = "UNAUTHORIZED"
    FORBIDDEN = "FORBIDDEN"
    NOT_FOUND = "NOT_FOUND"
    CONFLICT = "CONFLICT"
    INVALID_TRANSITION = "INVALID_TRANSITION"
    TOOL_NOT_FOUND = "TOOL_NOT_FOUND"
    POLICY_DENIED = "POLICY_DENIED"
    TOOL_FAILED = "TOOL_FAILED"
    INTERNAL_ERROR = "INTERNAL_ERROR"
    SCHEDULE_INVALID = "SCHEDULE_INVALID"
    CSRF_FAILED = "CSRF_FAILED"


DEFAULT_STATUS: dict[ErrorCode, int] = {
    ErrorCode.MODEL_TIMEOUT: 504,
    ErrorCode.MODEL_UNAVAILABLE: 503,
    ErrorCode.MODEL_INVALID_OUTPUT: 502,
    ErrorCode.CONNECTOR_UNAVAILABLE: 503,
    ErrorCode.CONNECTOR_PERMISSION_DENIED: 403,
    ErrorCode.TOOL_ARGUMENT_INVALID: 422,
    ErrorCode.TOOL_TIMEOUT: 504,
    ErrorCode.APPROVAL_REQUIRED: 409,
    ErrorCode.APPROVAL_REJECTED: 409,
    ErrorCode.TASK_LIMIT_REACHED: 429,
    ErrorCode.ARTIFACT_WRITE_FAILED: 500,
    ErrorCode.DATABASE_ERROR: 500,
    ErrorCode.TASK_CANCELLED: 409,
    ErrorCode.VALIDATION_ERROR: 422,
    ErrorCode.UNAUTHORIZED: 401,
    ErrorCode.FORBIDDEN: 403,
    ErrorCode.NOT_FOUND: 404,
    ErrorCode.CONFLICT: 409,
    ErrorCode.INVALID_TRANSITION: 409,
    ErrorCode.TOOL_NOT_FOUND: 404,
    ErrorCode.POLICY_DENIED: 403,
    ErrorCode.TOOL_FAILED: 502,
    ErrorCode.INTERNAL_ERROR: 500,
    ErrorCode.SCHEDULE_INVALID: 422,
    ErrorCode.CSRF_FAILED: 403,
}


class OrbitError(Exception):
    """Controlled, user-safe error returned by the API or raised by tools."""

    def __init__(
        self,
        code: ErrorCode | str,
        message: str,
        *,
        retryable: bool = False,
        status_code: Optional[int] = None,
        task_id: Optional[str] = None,
        details: Optional[dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        if isinstance(code, str):
            try:
                code = ErrorCode(code)
            except ValueError:
                code = ErrorCode.TOOL_FAILED
        self.code = code
        self.message = message
        self.retryable = retryable
        self.status_code = status_code or DEFAULT_STATUS.get(code, 400)
        self.task_id = task_id
        self.details = details

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "code": self.code.value,
            "message": self.message,
            "retryable": self.retryable,
        }
        if self.task_id:
            data["task_id"] = self.task_id
        if self.details:
            data["details"] = self.details
        return data


class ToolError(OrbitError):
    """Error raised while executing a tool step."""

    def __init__(
        self,
        code: ErrorCode | str,
        message: str,
        *,
        retryable: bool = False,
        details: Optional[dict[str, Any]] = None,
    ) -> None:
        super().__init__(code, message, retryable=retryable, details=details)
