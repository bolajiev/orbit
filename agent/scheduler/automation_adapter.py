"""Adapter for Fly.io Sprite Automations (Sprites 2 HTTP API).

Creates/updates/deletes an automation that runs ``scripts/run_schedule.sh``
inside the Sprite on the schedule's cron.  The command never embeds a token:
the script reads the runtime's internal token file on the Sprite.
"""
from __future__ import annotations

import logging
from typing import Any
from urllib.parse import quote

import httpx

from ..utils import redact_text, truncate

log = logging.getLogger("orbit.scheduler.automation")


class AutomationAdapter:
    def __init__(self, settings: Any) -> None:
        self.settings = settings

    @property
    def configured(self) -> bool:
        return bool(self.settings.sprites_token and self.settings.sprite_name)

    @staticmethod
    def automation_name(schedule_id: str) -> str:
        cleaned = "".join(c if c.isalnum() or c in "-_" else "_" for c in schedule_id)
        return f"orbit-{cleaned}"[:64]

    def _url(self, name: str) -> str:
        return (
            f"{self.settings.sprites_api_base.rstrip('/')}/sprites/"
            f"{quote(self.settings.sprite_name, safe='')}/automations/"
            f"{quote(name, safe='')}"
        )

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.settings.sprites_token}",
            "Sprites-Api-Version": "2026-12-01",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    def _safe_error(self, resp: httpx.Response) -> str:
        message = ""
        try:
            body = resp.json()
            if isinstance(body, dict):
                err = body.get("error")
                if isinstance(err, dict):
                    message = str(err.get("message") or err.get("code") or "")
                elif err:
                    message = str(err)
        except ValueError:
            message = ""
        return truncate(redact_text(message, 200), 200)

    def _cron_for(self, schedule: dict[str, Any]) -> str:
        if schedule.get("kind") == "once":
            from datetime import datetime, timezone
            from zoneinfo import ZoneInfo

            next_run = schedule.get("next_run_at")
            if not next_run:
                return schedule["schedule_expression"]
            dt = datetime.strptime(next_run, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
            try:
                local = dt.astimezone(ZoneInfo(schedule.get("timezone") or "UTC"))
            except Exception:
                local = dt
            return f"{local.minute} {local.hour} {local.day} {local.month} *"
        return schedule["schedule_expression"]

    async def upsert(self, schedule: dict[str, Any]) -> dict[str, Any]:
        name = schedule.get("automation_name") or self.automation_name(schedule["id"])
        if not self.configured:
            return {
                "automation_name": name,
                "status": "not_configured",
                "detail": "Sprites Automation credentials are not configured; SQLite-backed scheduler is active.",
            }
        cron_expr = self._cron_for(schedule)
        command = self.settings.schedule_command.format(schedule_id=schedule["id"])
        body = {
            "when": {
                "type": "cron",
                "expression": cron_expr,
                "timezone": schedule.get("timezone") or "UTC",
            },
            "action": {
                "type": "exec",
                "argv": ["/bin/sh", "-c", command],
                "after": "sleep_if_woken",
                "timeout": 300,
            },
        }
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(20.0, connect=8.0), follow_redirects=False) as client:
                resp = await client.put(self._url(name), headers=self._headers(), json=body)
        except httpx.HTTPError as exc:
            return {
                "automation_name": name,
                "status": "error",
                "detail": f"Sprite automation API unreachable ({type(exc).__name__}).",
            }
        if 200 <= resp.status_code < 300:
            detail = f"Sprites Automation registered (cron: {cron_expr}, tz: {schedule.get('timezone') or 'UTC'})."
            return {"automation_name": name, "status": "registered", "detail": detail}
        detail = f"Sprite automation API returned HTTP {resp.status_code}"
        msg = self._safe_error(resp)
        if msg:
            detail += f": {msg}"
        return {"automation_name": name, "status": "error", "detail": detail[:300]}

    async def set_enabled(self, schedule: dict[str, Any], enabled: bool) -> dict[str, Any]:
        name = schedule.get("automation_name") or self.automation_name(schedule["id"])
        if not self.configured:
            return {
                "automation_name": name,
                "status": "not_configured",
                "detail": "Sprites Automation credentials are not configured; SQLite-backed scheduler is active.",
            }
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(20.0, connect=8.0), follow_redirects=False) as client:
                resp = await client.patch(
                    self._url(name), headers=self._headers(), json={"enabled": enabled}
                )
        except httpx.HTTPError as exc:
            return {"automation_name": name, "status": "error", "detail": f"Sprite automation API unreachable ({type(exc).__name__})."}
        if 200 <= resp.status_code < 300:
            return {
                "automation_name": name,
                "status": "registered" if enabled else "paused",
                "detail": "Sprites Automation " + ("enabled." if enabled else "paused."),
            }
        if resp.status_code == 404:
            return {"automation_name": name, "status": "not_found", "detail": "Automation not found in Sprites."}
        return {"automation_name": name, "status": "error", "detail": f"Sprite automation API returned HTTP {resp.status_code}"}

    async def delete(self, schedule: dict[str, Any]) -> dict[str, Any]:
        name = schedule.get("automation_name") or self.automation_name(schedule["id"])
        if not self.configured:
            return {"automation_name": name, "status": "not_configured", "detail": "No automation configured."}
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(20.0, connect=8.0), follow_redirects=False) as client:
                resp = await client.delete(self._url(name), headers=self._headers())
        except httpx.HTTPError as exc:
            return {"automation_name": name, "status": "error", "detail": f"Sprite automation API unreachable ({type(exc).__name__})."}
        if resp.status_code in (200, 202, 204, 404):
            return {"automation_name": name, "status": "not_configured", "detail": "Sprites Automation removed."}
        return {"automation_name": name, "status": "error", "detail": f"Sprite automation API returned HTTP {resp.status_code}"}
