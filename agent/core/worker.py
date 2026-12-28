"""Background task worker: planning, sequential execution and schedule polling.

Runs as an asyncio background loop owned by the FastAPI process. All state is
persisted in SQLite before/after every transition, so browser connections are
irrelevant and restarts resume via the recovery manager.
"""
from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

from ..errors import ErrorCode, OrbitError
from ..utils import truncate, utcnow_iso
from .executor import ToolExecutor
from .recovery import recover_on_startup
from .state_machine import TERMINAL_STEP, TERMINAL_TASK, TaskStatus, transition_task

log = logging.getLogger("orbit.worker")


class TaskWorker:
    def __init__(self, rt: Any) -> None:
        self.rt = rt
        self.active: dict[str, asyncio.Task] = {}
        self._wake = asyncio.Event()
        self._stop = False
        self._loop_task: asyncio.Task | None = None
        self._executor = ToolExecutor(rt)
        self.recovered_actions: list[dict[str, Any]] = []
        self._started = False

    def wake(self) -> None:
        try:
            self._wake.set()
        except RuntimeError:
            pass

    async def start(self) -> None:
        if self._started:
            return
        self._started = True
        self.recovered_actions = recover_on_startup(self.rt)
        if self.recovered_actions:
            log.info("Recovery completed: %s task(s) handled", len(self.recovered_actions))
        self._loop_task = asyncio.create_task(self._run_loop(), name="orbit-worker-loop")

    async def stop(self) -> None:
        self._stop = True
        self._wake.set()
        if self._loop_task:
            self._loop_task.cancel()
            try:
                await self._loop_task
            except (asyncio.CancelledError, Exception):
                pass
        for task in list(self.active.values()):
            task.cancel()
        if self.active:
            await asyncio.gather(*list(self.active.values()), return_exceptions=True)
        self.active.clear()

    async def _run_loop(self) -> None:
        settings = self.rt.settings
        interval = max(0.15, min(float(settings.scheduler_poll_seconds), 0.75))
        while not self._stop:
            try:
                if settings.enable_local_scheduler:
                    await self.rt.scheduler.process_due_schedules()
            except asyncio.CancelledError:
                break
            except Exception as exc:
                log.error("Local scheduler loop error: %s", type(exc).__name__)
            try:
                await self._dispatch()
            except asyncio.CancelledError:
                break
            except Exception as exc:
                log.error("Worker dispatch error: %s", type(exc).__name__)
            try:
                self._wake.clear()
                await asyncio.wait_for(self._wake.wait(), timeout=interval)
            except asyncio.TimeoutError:
                pass
            except asyncio.CancelledError:
                break

    async def _dispatch(self) -> None:
        for tid, task in list(self.active.items()):
            if task.done():
                self.active.pop(tid, None)
                try:
                    task.exception()
                except (asyncio.CancelledError, Exception):
                    pass
        max_concurrent = max(1, int(self.rt.settings.max_concurrent_tasks))
        if len(self.active) >= max_concurrent:
            return
        runnable = self.rt.repo.list_runnable_task_ids(limit=50)
        for task_id in runnable:
            if len(self.active) >= max_concurrent:
                break
            if task_id in self.active:
                continue
            task = asyncio.create_task(self._run_task(task_id), name=f"orbit-task-{task_id}")
            self.active[task_id] = task

    async def _run_task(self, task_id: str) -> None:
        try:
            await self._execute_task(task_id)
        except asyncio.CancelledError:
            raise
        except OrbitError as exc:
            log.warning("Task failed with controlled error task_id=%s code=%s", task_id, exc.code.value)
            self.rt.orchestrator.fail_task(task_id, exc.code, exc.message)
        except Exception as exc:
            log.error("Task worker crashed task_id=%s type=%s", task_id, type(exc).__name__)
            self.rt.orchestrator.fail_task(
                task_id,
                ErrorCode.INTERNAL_ERROR,
                "The Orbit runtime encountered an unexpected error while executing this task.",
            )
        finally:
            self._wake.set()

    async def _plan_task(self, task_id: str) -> None:
        rt = self.rt
        repo = rt.repo
        task = repo.get_task(task_id)
        if task is None:
            return
        try:
            project = (
                repo.get_project(task["user_id"], task["project_id"])
                if task.get("project_id")
                else None
            )
            memory_context = rt.memory.retrieve_before_planning(
                user_id=task["user_id"],
                task_id=task_id,
                objective=task["objective"],
                project_id=task.get("project_id"),
            )
            snapshot = await rt.connector_discovery.refresh()
            plan, interpreted = await rt.planner.create_plan(
                task=task,
                memory_context=memory_context,
                project=project,
                connector_snapshot=snapshot,
            )
            current = repo.get_task(task_id)
            if (
                current is None
                or current["cancel_requested"]
                or current["status"] != TaskStatus.PLANNING.value
            ):
                return
            compact_memory = {
                "memories": memory_context.get("memories", []),
                "context_text": memory_context.get("context_text", ""),
                "count": memory_context.get("count", 0),
            }
            ok = repo.save_plan(
                task_id,
                interpreted=interpreted,
                memory_context=compact_memory,
                plan=plan,
                steps=plan["steps"],
            )
            if not ok:
                return
            repo.add_event(
                task_id,
                "task.plan.created",
                {
                    "task_id": task_id,
                    "objective": plan["objective"],
                    "deliverable": plan["deliverable"],
                    "steps": [
                        {
                            "id": s["id"],
                            "description": s["description"],
                            "tool": s["tool"],
                            "risk": s["risk"],
                            "depends_on": s["depends_on"],
                            "expected_output": s["expected_output"],
                            "arguments_summary": rt.registry.input_summary(s["tool"], s["arguments"]),
                        }
                        for s in plan["steps"]
                    ],
                    "notes": plan.get("notes", []),
                    "memory_count": compact_memory["count"],
                    "memory_ids": [m.get("id") for m in compact_memory["memories"]],
                },
            )
        except OrbitError as exc:
            current = repo.get_task(task_id)
            if current and (current["cancel_requested"] or current["status"] == "cancelled"):
                return
            rt.orchestrator.fail_task(task_id, exc.code, exc.message)
        except Exception as exc:
            log.error("Planning crashed task_id=%s type=%s", task_id, type(exc).__name__)
            current = repo.get_task(task_id)
            if current and (current["cancel_requested"] or current["status"] == "cancelled"):
                return
            rt.orchestrator.fail_task(
                task_id,
                ErrorCode.MODEL_INVALID_OUTPUT,
                "Planning failed because the runtime encountered an unexpected error.",
            )

    async def _execute_task(self, task_id: str) -> None:
        rt = self.rt
        repo = rt.repo
        task = repo.get_task(task_id)
        if task is None:
            return
        if task["cancel_requested"] or task["status"] == TaskStatus.CANCELLED.value:
            return
        if task["status"] == TaskStatus.QUEUED.value:
            claimed = repo.claim_task(
                task_id, ["queued"], TaskStatus.PLANNING.value, started_at=utcnow_iso()
            )
            if claimed is None:
                return
            repo.add_event(
                task_id,
                "task.planning.started",
                {
                    "task_id": task_id,
                    "objective": truncate(claimed["objective"], 200),
                    "planner_mode": rt.settings.effective_planner_mode,
                },
            )
            await self._plan_task(task_id)
            current = repo.get_task(task_id)
            if (
                current is None
                or current["cancel_requested"]
                or current["status"] != TaskStatus.PLANNING.value
            ):
                return
            try:
                task = transition_task(repo, task_id, TaskStatus.RUNNING.value)
            except OrbitError as exc:
                if exc.code != ErrorCode.INVALID_TRANSITION:
                    rt.orchestrator.fail_task(task_id, exc.code, exc.message)
                return
        elif task["status"] not in (TaskStatus.RUNNING.value, TaskStatus.RETRYING.value):
            return

        while True:
            task = repo.get_task(task_id)
            if task is None:
                return
            if task["cancel_requested"] or task["status"] == TaskStatus.CANCELLED.value:
                return
            if task["status"] == TaskStatus.AWAITING_APPROVAL.value:
                return
            if task["status"] in TERMINAL_TASK:
                return
            if task["status"] not in (TaskStatus.RUNNING.value, TaskStatus.RETRYING.value):
                return
            try:
                rt.policy.check_task_budget(task)
            except OrbitError as exc:
                rt.orchestrator.fail_task(task_id, exc.code, exc.message)
                return
            steps = repo.list_steps(task_id)
            if not steps:
                rt.orchestrator.fail_task(
                    task_id,
                    ErrorCode.VALIDATION_ERROR,
                    "Task has a plan but no executable steps.",
                )
                return
            if all(s["status"] in TERMINAL_STEP for s in steps):
                rt.orchestrator.complete_task(task_id, steps)
                return
            step = next(s for s in steps if s["status"] not in TERMINAL_STEP)
            outcome = await self._executor.run_step(task, step, steps)
            if outcome in ("paused", "terminal", "cancelled"):
                return
