"""Schedule validation, persistence and triggering.

Cron or one-time schedules live in SQLite.  When Sprites Automation
credentials are configured, creation also registers a real Sprite Automation
in Fly.io (Sprites 2 API).  A SQLite-backed poller acts as a safety net; it is
never the only persisted source of truth.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Callable
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from croniter import croniter

from ..database.repository import Repository
from ..errors import ErrorCode, OrbitError
from ..utils import iso, parse_iso, utcnow, utcnow_iso
from .automation_adapter import AutomationAdapter

log = logging.getLogger("orbit.scheduler")


def _normalize_tz(tz_name: str | None) -> str:
    name = (tz_name or "UTC").strip() or "UTC"
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        raise OrbitError(ErrorCode.SCHEDULE_INVALID, f"Unknown time zone: {name}")
    return name


def compute_next_run(expression: str, tz_name: str, *, base: datetime | None = None) -> dict[str, Any]:
    tz = _normalize_tz(tz_name)
    now = (base or utcnow()).astimezone(timezone.utc)
    raw = (expression or "").strip()
    if not raw:
        raise OrbitError(ErrorCode.SCHEDULE_INVALID, "Schedule expression is required.")
    if raw.lower().startswith("once:"):
        raw = raw[5:].strip()
    parts = raw.split()
    if len(parts) == 5:
        if not croniter.is_valid(raw):
            raise OrbitError(ErrorCode.SCHEDULE_INVALID, "Schedule cron expression is invalid.")
        try:
            local_now = now.astimezone(ZoneInfo(tz))
            nxt = croniter(raw, local_now).get_next(datetime)
        except Exception as exc:
            raise OrbitError(ErrorCode.SCHEDULE_INVALID, "Schedule cron expression could not be evaluated.") from exc
        if nxt.tzinfo is None:
            nxt = nxt.replace(tzinfo=ZoneInfo(tz))
        nxt_utc = nxt.astimezone(timezone.utc)
        if nxt_utc > now + timedelta(days=366 * 10):
            raise OrbitError(ErrorCode.SCHEDULE_INVALID, "Schedule is too far in the future.")
        return {
            "kind": "cron",
            "expression": raw,
            "timezone": tz,
            "next_run_at": iso(nxt_utc),
        }
    # One-time ISO-8601 timestamp (naive values are interpreted in the given time zone)
    text = raw
    try:
        if text.endswith("Z"):
            dt = datetime.fromisoformat(text[:-1] + "+00:00")
        else:
            dt = datetime.fromisoformat(text)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=ZoneInfo(tz))
        dt_utc = dt.astimezone(timezone.utc)
    except ValueError as exc:
        raise OrbitError(
            ErrorCode.SCHEDULE_INVALID,
            "Schedule must be a 5-field cron expression or an ISO-8601 timestamp.",
        ) from exc
    if dt_utc <= now - timedelta(seconds=5):
        raise OrbitError(ErrorCode.SCHEDULE_INVALID, "One-time schedule must be in the future.")
    return {
        "kind": "once",
        "expression": iso(dt_utc),
        "timezone": tz,
        "next_run_at": iso(dt_utc),
    }


def next_occurrence_after(schedule: dict[str, Any], after_iso: str) -> tuple[str | None, bool]:
    """Compute the next run after a given UTC instant. Returns (next_run_or_None, disable)."""
    kind = schedule.get("kind", "cron")
    tz = schedule.get("timezone") or "UTC"
    try:
        after = parse_iso(after_iso).astimezone(ZoneInfo(tz))
    except Exception:
        after = utcnow().astimezone(ZoneInfo(tz))
    if kind == "once":
        return None, True
    expr = schedule.get("schedule_expression") or ""
    try:
        nxt = croniter(expr, after).get_next(datetime)
        if nxt.tzinfo is None:
            nxt = nxt.replace(tzinfo=ZoneInfo(tz))
        return iso(nxt.astimezone(timezone.utc)), False
    except Exception:
        return None, True


class SchedulerService:
    def __init__(self, settings: Any, repo: Repository) -> None:
        self.settings = settings
        self.repo = repo
        self.adapter = AutomationAdapter(settings)
        self.wake: Callable[[], None] | None = None

    def set_wake_callback(self, fn: Callable[[], None] | None) -> None:
        self.wake = fn

    def _notify(self) -> None:
        if self.wake:
            try:
                self.wake()
            except Exception:
                pass

    async def create_schedule(
        self,
        *,
        user_id: str,
        template: dict[str, Any],
        expression: str,
        timezone_name: str = "UTC",
        name: str | None = None,
    ) -> dict[str, Any]:
        if not template.get("objective") or len(str(template["objective"]).strip()) < 3:
            raise OrbitError(ErrorCode.SCHEDULE_INVALID, "Scheduled task objective is required.")
        if template.get("project_id"):
            if not self.repo.get_project(user_id, template["project_id"]):
                raise OrbitError(ErrorCode.NOT_FOUND, "Project not found.")
        computed = compute_next_run(expression, timezone_name)
        automation_name = AutomationAdapter.automation_name("pending")
        schedule = self.repo.create_schedule(
            user_id,
            (name or "").strip()[:80] or None,
            template,
            computed["expression"],
            computed["timezone"],
            computed["kind"],
            computed["next_run_at"],
            automation_name=None,
        )
        automation_name = AutomationAdapter.automation_name(schedule["id"])
        schedule = self.repo.update_schedule(
            schedule["id"],
            {"automation_name": automation_name},
        ) or schedule
        try:
            result = await self.adapter.upsert(schedule)
        except Exception as exc:  # pragma: no cover - defensive
            result = {"status": "error", "detail": f"Automation registration failed ({type(exc).__name__})."}
        updated = self.repo.update_schedule(
            schedule["id"],
            {
                "automation_name": result.get("automation_name") or automation_name,
                "automation_status": result.get("status", "error"),
                "automation_detail": result.get("detail"),
            },
        )
        return updated or schedule

    async def update_schedule(
        self, user_id: str, schedule_id: str, updates: dict[str, Any]
    ) -> dict[str, Any]:
        schedule = self.repo.get_schedule(user_id, schedule_id)
        if not schedule:
            raise OrbitError(ErrorCode.NOT_FOUND, "Schedule not found.")
        fields: dict[str, Any] = {}
        new_template = dict(schedule["task_template"])
        template_patch = updates.get("task_template")
        if template_patch:
            new_template.update({k: v for k, v in template_patch.items() if v is not None})
            if new_template.get("project_id") and not self.repo.get_project(
                user_id, new_template["project_id"]
            ):
                raise OrbitError(ErrorCode.NOT_FOUND, "Project not found.")
            from ..utils import json_dumps

            fields["task_template_json"] = json_dumps(new_template)
        if "name" in updates and updates["name"] is not None:
            fields["name"] = str(updates["name"]).strip()[:80] or None
        expression = updates.get("schedule_expression") or schedule["schedule_expression"]
        tz_name = updates.get("timezone") or schedule["timezone"]
        enabled = updates.get("enabled")
        if enabled is None:
            enabled = schedule["enabled"]
        enabled = bool(enabled)
        expr_changed = expression != schedule["schedule_expression"] or tz_name != schedule["timezone"]
        recompute = expr_changed or (enabled and not schedule["enabled"])
        if recompute:
            if not enabled and not expr_changed:
                fields.update({"timezone": _normalize_tz(tz_name), "enabled": 0})
            else:
                computed = compute_next_run(expression, tz_name)
                fields.update(
                    {
                        "schedule_expression": computed["expression"],
                        "timezone": computed["timezone"],
                        "kind": computed["kind"],
                        "next_run_at": computed["next_run_at"],
                        "enabled": 1 if enabled else 0,
                    }
                )
        elif not enabled:
            fields.update({"enabled": 0, "next_run_at": None})
        elif enabled:
            fields["enabled"] = 1
        updated = self.repo.update_schedule(schedule_id, fields) or schedule
        # Sync automation registration with the schedule state.
        try:
            if not updated["enabled"]:
                result = await self.adapter.set_enabled(updated, False)
            else:
                if expr_changed:
                    # Time zones cannot be changed in place; recreate cleanly.
                    await self.adapter.delete(schedule)
                    updated = self.repo.update_schedule(schedule_id, {}) or updated
                result = await self.adapter.upsert(updated)
            updated = self.repo.update_schedule(
                schedule_id,
                {
                    "automation_name": result.get("automation_name", updated.get("automation_name")),
                    "automation_status": result.get("status", "error"),
                    "automation_detail": result.get("detail"),
                },
            ) or updated
        except Exception as exc:  # pragma: no cover
            log.warning("Automation sync failed: %s", type(exc).__name__)
        return updated

    async def delete_schedule(self, user_id: str, schedule_id: str) -> bool:
        schedule = self.repo.get_schedule(user_id, schedule_id)
        if not schedule:
            return False
        if self.adapter.configured and schedule.get("automation_name"):
            try:
                await self.adapter.delete(schedule)
            except Exception as exc:  # pragma: no cover
                log.warning("Automation delete failed: %s", type(exc).__name__)
        return self.repo.delete_schedule(user_id, schedule_id)

    def _template_for_task(self, schedule: dict[str, Any], user_id: str) -> dict[str, Any]:
        template = schedule["task_template"]
        objective = str(template.get("objective") or "").strip()
        if len(objective) < 3:
            raise OrbitError(ErrorCode.SCHEDULE_INVALID, "Scheduled task template has no objective.")
        project_id = template.get("project_id")
        if project_id and not self.repo.get_project(user_id, project_id):
            project_id = None
        return {
            "objective": objective,
            "project_id": project_id,
            "execution_mode": template.get("execution_mode") or "autonomous",
        }

    def _spawn_task(
        self, schedule: dict[str, Any], triggered_by: str, scheduled_for: str | None
    ) -> dict[str, Any]:
        template = self._template_for_task(schedule, schedule["user_id"])
        task = self.repo.create_task(
            schedule["user_id"],
            template["objective"],
            template["project_id"],
            template["execution_mode"],
            source_schedule_id=schedule["id"],
            timezone=schedule.get("timezone") or "UTC",
        )
        self.repo.record_schedule_run(schedule["id"], task["id"], triggered_by, scheduled_for)
        self._notify()
        return task

    async def run_now(self, user_id: str, schedule_id: str) -> dict[str, Any]:
        """Authenticated dashboard 'Run now': spawn a task without moving the next run."""
        schedule = self.repo.get_schedule(user_id, schedule_id)
        if not schedule:
            raise OrbitError(ErrorCode.NOT_FOUND, "Schedule not found.")
        task = self._spawn_task(schedule, "manual", None)
        self.repo.update_schedule(schedule_id, {"last_run_at": utcnow_iso()})
        return {
            "schedule_id": schedule_id,
            "task_id": task["id"],
            "task_status": task["status"],
            "next_run_at": schedule.get("next_run_at"),
        }

    async def trigger_internal(
        self, schedule_id: str, *, triggered_by: str = "sprite_automation"
    ) -> dict[str, Any]:
        """Entry point for a Sprite Automation (or manual internal trigger)."""
        schedule = self.repo.get_schedule_internal(schedule_id)
        if not schedule:
            raise OrbitError(ErrorCode.NOT_FOUND, "Schedule not found.")
        now = utcnow()
        recent = self.repo.recent_schedule_run(schedule_id, iso(now - timedelta(seconds=45)))
        if recent:
            return {
                "schedule_id": schedule_id,
                "task_id": recent.get("task_id"),
                "deduplicated": True,
                "skipped": False,
            }
        if not schedule["enabled"]:
            return {"schedule_id": schedule_id, "task_id": None, "deduplicated": False, "skipped": True, "reason": "disabled"}
        next_run = schedule.get("next_run_at")
        should_claim = bool(
            next_run and parse_iso(next_run) <= now + timedelta(seconds=90)
        )
        if should_claim:
            disable = schedule.get("kind") == "once"
            new_next, auto_disable = next_occurrence_after(schedule, next_run)
            if disable or auto_disable:
                new_next, disable = None, True
            claimed = self.repo.claim_schedule_slot(
                schedule_id, next_run, new_next, disable=disable
            )
            if not claimed:
                recent = self.repo.recent_schedule_run(schedule_id, iso(now - timedelta(seconds=45)))
                return {
                    "schedule_id": schedule_id,
                    "task_id": recent.get("task_id") if recent else None,
                    "deduplicated": True,
                    "skipped": False,
                }
            task = self._spawn_task(claimed, triggered_by, next_run)
            if disable and self.adapter.configured:
                try:
                    await self.adapter.set_enabled(claimed, False)
                except Exception:
                    pass
            return {
                "schedule_id": schedule_id,
                "task_id": task["id"],
                "deduplicated": False,
                "skipped": False,
                "next_run_at": new_next,
            }
        # Manual "run now": create a task without moving the schedule.
        task = self._spawn_task(schedule, triggered_by, None)
        self.repo.update_schedule(schedule_id, {"last_run_at": utcnow_iso()})
        return {
            "schedule_id": schedule_id,
            "task_id": task["id"],
            "deduplicated": False,
            "skipped": False,
            "next_run_at": schedule.get("next_run_at"),
        }

    async def process_due_schedules(self) -> list[dict[str, Any]]:
        """SQLite-backed safety net. Claims each due slot atomically."""
        results: list[dict[str, Any]] = []
        now = utcnow()
        for schedule in self.repo.due_schedules(iso(now)):
            if not schedule.get("enabled"):
                continue
            old_next = schedule.get("next_run_at")
            if not old_next:
                continue
            disable = schedule.get("kind") == "once"
            new_next, auto_disable = next_occurrence_after(schedule, old_next)
            if disable or auto_disable:
                new_next, disable = None, True
            claimed = self.repo.claim_schedule_slot(
                schedule["id"], old_next, new_next, disable=disable
            )
            if not claimed:
                continue
            try:
                task = self._spawn_task(claimed, "local_scheduler", old_next)
                results.append({"schedule_id": schedule["id"], "task_id": task["id"]})
            except OrbitError as exc:
                log.warning("Schedule %s trigger failed: %s", schedule["id"], exc.code.value)
        return results
