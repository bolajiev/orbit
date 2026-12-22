"""Box connector tools (list folder, upload generated report with approval)."""
from __future__ import annotations

import json
from typing import Any

from ...errors import ErrorCode, ToolError
from ...utils import truncate
from ..context import ToolContext
from ..schemas import BoxListFolderArgs, BoxUploadReportArgs


async def box_list_folder(ctx: ToolContext, args: BoxListFolderArgs) -> dict[str, Any]:
    entry = await ctx.connector_discovery.require_connected("box")
    path = f"/2.0/folders/{args.folder_id}/items"
    resp = await ctx.connector_client.request(
        entry,
        "GET",
        path,
        params={"fields": "id,name,type,size,modified_at", "limit": args.max_items},
    )
    ctx.connector_client.raise_for_status(resp, "box")
    data = resp.get("data")
    if not isinstance(data, dict) or not isinstance(data.get("entries"), list):
        raise ToolError(
            ErrorCode.TOOL_FAILED,
            "Box connector response could not be verified as a folder listing.",
            retryable=False,
        )
    entries = []
    for item in data["entries"][: args.max_items]:
        if not isinstance(item, dict):
            continue
        entries.append(
            {
                "id": item.get("id"),
                "name": truncate(str(item.get("name") or ""), 200),
                "type": item.get("type"),
                "size": item.get("size"),
                "modified_at": item.get("modified_at"),
            }
        )
    return {
        "connector": "box",
        "source": "sprites_connector_gateway",
        "operation": "list_folder",
        "folder_id": args.folder_id,
        "entries": entries,
        "total_count": data.get("total_count"),
        "upstream_status": resp.get("status_code"),
        "request": {"method": "GET", "path": path},
        "retrieved_at": resp.get("retrieved_at"),
    }


async def box_upload_report(ctx: ToolContext, args: BoxUploadReportArgs) -> dict[str, Any]:
    entry = await ctx.connector_discovery.require_connected("box")
    artifact_id = args.artifact_id
    if args.use_step:
        prior = ctx.prior(args.use_step)
        artifact_id = prior.get("artifact_id") or artifact_id
    if not artifact_id:
        raise ToolError(
            ErrorCode.TOOL_ARGUMENT_INVALID,
            "No artifact is available to upload. Generate a report first.",
            retryable=False,
        )
    artifact = ctx.repo.get_artifact(ctx.user_id, artifact_id)
    if not artifact:
        raise ToolError(ErrorCode.NOT_FOUND, "Artifact not found.", retryable=False)
    content = ctx.artifact_generator.storage.read_text(artifact["storage_path"])
    attributes = json.dumps(
        {"name": artifact["filename"], "parent": {"id": args.folder_id}}
    )
    path = "/2.0/files/content"
    resp = await ctx.connector_client.request(
        entry,
        "POST",
        path,
        form_data={"attributes": attributes},
        files={
            "file": (
                artifact["filename"],
                content.encode("utf-8"),
                artifact.get("mime_type") or "text/markdown",
            )
        },
    )
    ctx.connector_client.raise_for_status(resp, "box")
    data = resp.get("data")
    entries = data.get("entries") if isinstance(data, dict) else None
    if not isinstance(entries, list) or not entries or not isinstance(entries[0], dict) or not entries[0].get("id"):
        raise ToolError(
            ErrorCode.TOOL_FAILED,
            "Box upload response could not be verified as a created file.",
            retryable=False,
        )
    created = entries[0]
    return {
        "connector": "box",
        "source": "sprites_connector_gateway",
        "operation": "upload_report",
        "artifact_id": artifact["id"],
        "filename": artifact["filename"],
        "folder_id": args.folder_id,
        "box_file_id": created.get("id"),
        "box_file_name": created.get("name"),
        "upstream_status": resp.get("status_code"),
        "request": {"method": "POST", "path": path},
        "retrieved_at": resp.get("retrieved_at"),
    }
