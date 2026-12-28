"""Artifact routes: list, metadata, authenticated download."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import FileResponse

from ...errors import ErrorCode, OrbitError
from ..dependencies import get_current_user, get_rt

router = APIRouter(prefix="/api/artifacts", tags=["artifacts"])


def _raise_not_found(message: str) -> None:
    raise OrbitError(ErrorCode.NOT_FOUND, message)


@router.get("")
async def list_artifacts(
    request: Request,
    current: dict[str, Any] = Depends(get_current_user),
    task_id: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=200),
) -> dict[str, Any]:
    rt = get_rt(request)
    if task_id:
        rt.repo.get_task_for_user(current["id"], task_id) or _raise_not_found("Task not found.")
    artifacts = rt.repo.list_artifacts(current["id"], task_id=task_id, limit=limit)
    return {"artifacts": artifacts, "count": len(artifacts)}


@router.get("/{artifact_id}")
async def get_artifact(
    artifact_id: str, request: Request, current: dict[str, Any] = Depends(get_current_user)
) -> dict[str, Any]:
    rt = get_rt(request)
    artifact = rt.repo.get_artifact(current["id"], artifact_id)
    if not artifact:
        raise OrbitError(ErrorCode.NOT_FOUND, "Artifact not found.")
    return {"artifact": artifact}


@router.get("/{artifact_id}/download")
async def download_artifact(
    artifact_id: str, request: Request, current: dict[str, Any] = Depends(get_current_user)
) -> FileResponse:
    rt = get_rt(request)
    artifact = rt.repo.get_artifact(current["id"], artifact_id)
    if not artifact:
        raise OrbitError(ErrorCode.NOT_FOUND, "Artifact not found.")
    path = rt.artifact_storage.path_for(artifact["storage_path"])
    return FileResponse(
        path,
        media_type=artifact.get("mime_type") or "application/octet-stream",
        filename=artifact["filename"],
    )
