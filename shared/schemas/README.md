# Shared schemas

- `plan.schema.json` — planner output contract (mirrors `PlanOutput` / `PlanStepModel` in `agent/core/planner.py`).
- Runtime API schemas (tasks, memory, artifacts, schedules, integrations, approvals) are defined as Pydantic models in `agent/api/routes/*.py` and surfaced at `/api/openapi.json` when `ORBIT_APP_ENV` is not `production`.
- Canonical task/step statuses live in `agent/core/state_machine.py`; standardized error codes live in `agent/errors.py`.
