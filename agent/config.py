"""Orbit runtime configuration.

All driving parameters are loaded from environment variables with the
``ORBIT_`` prefix. Secrets are never logged or returned through the API.
"""
from __future__ import annotations

import secrets
from pathlib import Path
from typing import Literal, Optional

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="ORBIT_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Orbit"
    version: str = "1.0.0"
    app_env: Literal["development", "test", "production"] = "development"

    # Durable storage
    data_dir: Path = Path("./data")
    database_path: Optional[Path] = None
    artifact_dir: Optional[Path] = None

    # Authentication / sessions
    session_secret: str = ""
    session_ttl_hours: int = 168
    cookie_secure: bool = False
    extra_cors_origins: str = ""

    # Model provider (OpenAI-compatible). Empty means deterministic planner.
    model_base_url: str = ""
    model_name: str = ""
    model_api_key: str = ""
    model_timeout_seconds: int = 60
    model_max_retries: int = 2
    model_input_cost_per_mtok: float = 0.0
    model_output_cost_per_mtok: float = 0.0
    planner_mode: Literal["auto", "heuristic", "llm"] = "auto"
    max_model_tokens_per_task: int = 100_000
    max_cost_per_task_usd: float = 1.0

    # Execution limits (all configurable, not hard-coded product truths)
    max_steps: int = 12
    max_attempts: int = 3
    max_concurrent_tasks: int = 2
    tool_timeout_seconds: int = 120
    task_timeout_seconds: int = 900

    # Research
    research_timeout_seconds: int = 15
    research_max_sources: int = 5
    research_max_page_chars: int = 6000

    # Sprites connector gateway
    connector_list_url: str = ""
    connector_timeout_seconds: int = 30

    # Sprites automations (Sprites 2 HTTP API)
    sprites_api_base: str = "https://api.sprites.dev/v1"
    sprites_token: str = ""
    sprite_name: str = ""
    schedule_command: str = "/opt/orbit/scripts/run_schedule.sh {schedule_id}"

    # Scheduler safety net (SQLite-backed; never in-memory-only)
    enable_local_scheduler: bool = True
    scheduler_poll_seconds: float = 3.0
    internal_token: str = ""

    # Used for local scripts/tests only; request-specific override supported.
    cors_origins: str = Field(
        default="http://localhost:3010,http://127.0.0.1:3010,http://localhost:3000,http://127.0.0.1:3000"
    )

    @model_validator(mode="after")
    def _resolve_paths(self) -> "Settings":
        base = Path(self.data_dir).expanduser()
        if self.database_path is None:
            self.database_path = base / "orbit.db"
        if self.artifact_dir is None:
            self.artifact_dir = base / "artifacts"
        return self

    @property
    def db_path(self) -> Path:
        assert self.database_path is not None
        return Path(self.database_path)

    @property
    def artifacts_path(self) -> Path:
        assert self.artifact_dir is not None
        return Path(self.artifact_dir)

    @property
    def cors_origin_list(self) -> list[str]:
        origins = [o.strip() for o in self.cors_origins.split(",") if o.strip()]
        origins += [o.strip() for o in self.extra_cors_origins.split(",") if o.strip()]
        return origins

    @property
    def llm_enabled(self) -> bool:
        return bool(self.model_base_url and self.model_name)

    @property
    def effective_planner_mode(self) -> Literal["heuristic", "llm"]:
        if self.planner_mode == "heuristic":
            return "heuristic"
        if self.planner_mode == "llm":
            return "llm"
        return "llm" if self.llm_enabled else "heuristic"

    @property
    def secrets_dir(self) -> Path:
        return self.db_path.parent

    def ensure_secrets(self) -> None:
        """Create local secret files on first boot with owner-only permissions."""
        self.secrets_dir.mkdir(parents=True, exist_ok=True)
        if not self.session_secret:
            self.session_secret = _load_or_create_secret(self.secrets_dir / ".session_secret")
        if not self.internal_token:
            self.internal_token = _load_or_create_secret(self.secrets_dir / ".internal_token")

    def public_summary(self) -> dict:
        """Safe settings summary for the API (never includes secrets or paths)."""
        return {
            "app_env": self.app_env,
            "version": self.version,
            "planner_mode": self.effective_planner_mode,
            "llm_configured": self.llm_enabled,
            "model_name": self.model_name or None,
            "limits": {
                "max_steps": self.max_steps,
                "max_attempts": self.max_attempts,
                "max_concurrent_tasks": self.max_concurrent_tasks,
                "tool_timeout_seconds": self.tool_timeout_seconds,
                "task_timeout_seconds": self.task_timeout_seconds,
            },
            "research": {
                "max_sources": self.research_max_sources,
                "timeout_seconds": self.research_timeout_seconds,
            },
            "scheduler": {
                "local_scheduler_enabled": self.enable_local_scheduler,
                "sprite_automations_configured": bool(
                    self.sprites_token and self.sprite_name
                ),
            },
            "connector_gateway_configured": bool(self.connector_list_url),
        }


def _load_or_create_secret(path: Path) -> str:
    try:
        if path.exists():
            value = path.read_text(encoding="utf-8").strip()
            if value:
                return value
    except OSError:
        pass
    value = secrets.token_urlsafe(48)
    path.write_text(value, encoding="utf-8")
    try:
        path.chmod(0o600)
    except OSError:
        pass
    return value
