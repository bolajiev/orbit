"""Typed argument schemas for every registered Orbit tool."""
from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

STEP_KEY_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
SLUG_RE = re.compile(r"^[A-Za-z0-9_.-]{1,100}$")


class ToolArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class MemorySearchArgs(ToolArgs):
    query: str = Field(min_length=2, max_length=300)
    memory_types: list[Literal["long_term", "episodic"]] | None = None
    limit: int = Field(default=5, ge=1, le=10)


class MemorySaveArgs(ToolArgs):
    content: str = Field(min_length=3, max_length=2000)
    memory_type: Literal["long_term"] = "long_term"
    project_id: str | None = Field(default=None, max_length=64)


class ProjectGetArgs(ToolArgs):
    project_id: str | None = Field(default=None, max_length=64)


class ResearchSearchArgs(ToolArgs):
    query: str = Field(min_length=2, max_length=300)
    max_results: int = Field(default=5, ge=1, le=8)


class ResearchFetchArgs(ToolArgs):
    use_step: str | None = Field(default=None, max_length=64)
    urls: list[str] | None = Field(default=None, max_length=8)
    max_pages: int = Field(default=3, ge=1, le=5)
    focus: str | None = Field(default=None, max_length=300)

    @field_validator("use_step")
    @classmethod
    def _valid_key(cls, v: str | None) -> str | None:
        if v is not None and not STEP_KEY_RE.match(v):
            raise ValueError("use_step must be a plan step id")
        return v

    @field_validator("urls")
    @classmethod
    def _valid_urls(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return v
        for url in v:
            if not isinstance(url, str) or not url.startswith(("http://", "https://")) or len(url) > 1000:
                raise ValueError("urls must contain http(s) URLs under 1000 characters")
        return v

    @model_validator(mode="after")
    def _need_source(self) -> "ResearchFetchArgs":
        if not self.use_step and not self.urls:
            raise ValueError("provide use_step or urls")
        return self


class GenerateReportArgs(ToolArgs):
    title: str = Field(min_length=2, max_length=120)
    use_steps: list[str] = Field(default_factory=list, max_length=12)
    memory_query: str | None = Field(default=None, max_length=300)
    include_project_context: bool = True

    @field_validator("use_steps")
    @classmethod
    def _valid_keys(cls, v: list[str]) -> list[str]:
        for key in v:
            if not STEP_KEY_RE.match(key):
                raise ValueError("use_steps must contain plan step ids")
        if len(set(v)) != len(v):
            raise ValueError("use_steps contains duplicates")
        return v


class ScheduleCreateArgs(ToolArgs):
    objective: str = Field(min_length=3, max_length=2000)
    schedule_expression: str = Field(min_length=1, max_length=120)
    timezone: str = Field(default="UTC", min_length=1, max_length=64)
    name: str | None = Field(default=None, max_length=80)


class ConnectorStatusArgs(ToolArgs):
    name: str | None = Field(default=None, max_length=60)


class ConnectorReadArgs(ToolArgs):
    connector: str = Field(min_length=2, max_length=80)
    path: str = Field(min_length=1, max_length=500)

    @field_validator("connector")
    @classmethod
    def _connector_name(cls, v: str) -> str:
        v = v.strip().lower()
        if not re.match(r"^[a-z0-9][a-z0-9_-]{1,79}$", v):
            raise ValueError("connector must be a lowercase connector name")
        return v

    @field_validator("path")
    @classmethod
    def _path(cls, v: str) -> str:
        if not v.startswith("/") or "//" in v or ".." in v or "://" in v or "\\" in v:
            raise ValueError("path must be a safe absolute API path")
        return v


class GithubRepoActivityArgs(ToolArgs):
    owner: str = Field(min_length=1, max_length=100)
    repo: str = Field(min_length=1, max_length=100)
    max_items: int = Field(default=5, ge=1, le=10)

    @field_validator("owner", "repo")
    @classmethod
    def _slug(cls, v: str) -> str:
        if not SLUG_RE.match(v) or v in (".", ".."):
            raise ValueError("must be a valid GitHub owner/repository name")
        return v


class GithubCreateIssueArgs(ToolArgs):
    owner: str = Field(min_length=1, max_length=100)
    repo: str = Field(min_length=1, max_length=100)
    title: str = Field(min_length=3, max_length=200)
    body: str = Field(default="", max_length=5000)

    @field_validator("owner", "repo")
    @classmethod
    def _slug(cls, v: str) -> str:
        if not SLUG_RE.match(v) or v in (".", ".."):
            raise ValueError("must be a valid GitHub owner/repository name")
        return v


class BoxListFolderArgs(ToolArgs):
    folder_id: str = Field(default="0", min_length=1, max_length=64)
    max_items: int = Field(default=10, ge=1, le=20)

    @field_validator("folder_id")
    @classmethod
    def _folder(cls, v: str) -> str:
        if not re.match(r"^[A-Za-z0-9_-]{1,64}$", v):
            raise ValueError("folder_id must be alphanumeric")
        return v


class BoxUploadReportArgs(ToolArgs):
    use_step: str | None = Field(default=None, max_length=64)
    artifact_id: str | None = Field(default=None, max_length=64)
    folder_id: str = Field(default="0", min_length=1, max_length=64)

    @field_validator("use_step")
    @classmethod
    def _step(cls, v: str | None) -> str | None:
        if v is not None and not STEP_KEY_RE.match(v):
            raise ValueError("use_step must be a plan step id")
        return v

    @field_validator("folder_id")
    @classmethod
    def _folder(cls, v: str) -> str:
        if not re.match(r"^[A-Za-z0-9_-]{1,64}$", v):
            raise ValueError("folder_id must be alphanumeric")
        return v

    @model_validator(mode="after")
    def _need_artifact(self) -> "BoxUploadReportArgs":
        if not self.use_step and not self.artifact_id:
            raise ValueError("provide use_step or artifact_id")
        return self
