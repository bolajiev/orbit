"""GitHub connector tools (read activity, create issue with approval)."""
from __future__ import annotations

from typing import Any

from ...errors import ErrorCode, ToolError
from ...utils import redact_text, truncate
from ..context import ToolContext
from ..schemas import GithubCreateIssueArgs, GithubRepoActivityArgs


async def github_get_repo_activity(ctx: ToolContext, args: GithubRepoActivityArgs) -> dict[str, Any]:
    entry = await ctx.connector_discovery.require_connected("github")
    base_path = f"/repos/{args.owner}/{args.repo}"
    resp = await ctx.connector_client.request(entry, "GET", base_path)
    ctx.connector_client.raise_for_status(resp, "github")
    data = resp.get("data")
    if not isinstance(data, dict) or not data.get("full_name"):
        raise ToolError(
            ErrorCode.TOOL_FAILED,
            "GitHub connector response could not be verified as a repository.",
            retryable=False,
        )
    repo_summary = {
        "full_name": data.get("full_name"),
        "description": truncate(str(data.get("description") or ""), 300),
        "html_url": data.get("html_url"),
        "default_branch": data.get("default_branch"),
        "language": data.get("language"),
        "stars": data.get("stargazers_count"),
        "open_issues_count": data.get("open_issues_count"),
        "pushed_at": data.get("pushed_at"),
    }
    issues: list[dict[str, Any]] = []
    issues_status: int | None = None
    issues_error: str | None = None
    issues_resp = await ctx.connector_client.request(
        entry,
        "GET",
        f"{base_path}/issues",
        params={"state": "open", "per_page": args.max_items, "sort": "updated", "direction": "desc"},
    )
    issues_status = issues_resp.get("status_code")
    if issues_resp.get("ok"):
        raw_issues = issues_resp.get("data")
        if isinstance(raw_issues, list):
            for item in raw_issues[: args.max_items]:
                if not isinstance(item, dict):
                    continue
                issues.append(
                    {
                        "number": item.get("number"),
                        "title": truncate(str(item.get("title") or ""), 200),
                        "state": item.get("state"),
                        "is_pull_request": bool(item.get("pull_request")),
                        "html_url": item.get("html_url"),
                        "updated_at": item.get("updated_at"),
                        "user": (item.get("user") or {}).get("login") if isinstance(item.get("user"), dict) else None,
                    }
                )
        else:
            issues_error = "Issues response had an unexpected shape."
    else:
        issues_error = truncate(
            redact_text(str(issues_resp.get("text_excerpt") or f"HTTP {issues_status}"), 160),
            160,
        )
    return {
        "connector": "github",
        "source": "sprites_connector_gateway",
        "operation": "read_repository_activity",
        "repository": f"{args.owner}/{args.repo}",
        "repo": repo_summary,
        "issues": issues,
        "issues_status": issues_status,
        "issues_error": issues_error,
        "upstream_status": resp.get("status_code"),
        "request": {"method": "GET", "path": base_path},
        "retrieved_at": resp.get("retrieved_at"),
    }


async def github_create_issue(ctx: ToolContext, args: GithubCreateIssueArgs) -> dict[str, Any]:
    entry = await ctx.connector_discovery.require_connected("github")
    path = f"/repos/{args.owner}/{args.repo}/issues"
    resp = await ctx.connector_client.request(
        entry,
        "POST",
        path,
        json_body={"title": args.title, "body": args.body or ""},
    )
    ctx.connector_client.raise_for_status(resp, "github")
    data = resp.get("data")
    if not isinstance(data, dict) or not data.get("number") or not data.get("html_url"):
        raise ToolError(
            ErrorCode.TOOL_FAILED,
            "GitHub issue creation could not be verified from the connector response.",
            retryable=False,
        )
    return {
        "connector": "github",
        "source": "sprites_connector_gateway",
        "operation": "create_issue",
        "repository": f"{args.owner}/{args.repo}",
        "issue_number": data.get("number"),
        "issue_url": data.get("html_url"),
        "title": data.get("title"),
        "state": data.get("state"),
        "request": {"method": "POST", "path": path},
        "upstream_status": resp.get("status_code"),
        "retrieved_at": resp.get("retrieved_at"),
    }
