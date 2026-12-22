"""Runtime container wiring all Orbit services together."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from .artifacts.generator import ArtifactGenerator
from .artifacts.storage import ArtifactStorage
from .core.orchestrator import Orchestrator
from .core.planner import Planner
from .core.policy import PolicyEngine
from .core.worker import TaskWorker
from .database.db import Database
from .database.repository import Repository
from .integrations.connector_client import ConnectorClient
from .integrations.connector_discovery import ConnectorDiscovery
from .memory.manager import MemoryManager
from .model.client import ModelClient
from .scheduler.service import SchedulerService
from .tools.registry import ToolRegistry, build_registry
from .tools.research import ResearchService

log = logging.getLogger("orbit.runtime")


@dataclass
class Runtime:
    settings: Any
    db: Database
    repo: Repository
    memory: MemoryManager
    registry: ToolRegistry
    connector_discovery: ConnectorDiscovery
    connector_client: ConnectorClient
    research: ResearchService
    artifact_storage: ArtifactStorage
    artifact_generator: ArtifactGenerator
    scheduler: SchedulerService
    model: ModelClient
    policy: PolicyEngine
    planner: Planner
    orchestrator: Orchestrator
    worker: TaskWorker


def build_runtime(settings: Any) -> Runtime:
    settings.ensure_secrets()
    # Ensure durable directories exist before the DB is opened.
    settings.db_path.parent.mkdir(parents=True, exist_ok=True)
    settings.artifacts_path.mkdir(parents=True, exist_ok=True)
    db = Database(settings.db_path)
    repo = Repository(db)
    memory = MemoryManager(repo)
    registry = build_registry()
    connector_discovery = ConnectorDiscovery(settings)
    connector_client = ConnectorClient(settings)
    research = ResearchService(settings)
    artifact_storage = ArtifactStorage(settings.artifacts_path)
    artifact_generator = ArtifactGenerator(repo, artifact_storage)
    scheduler = SchedulerService(settings, repo)
    model = ModelClient(settings, repo)
    policy = PolicyEngine(registry, repo, settings)
    planner = Planner(
        settings=settings,
        registry=registry,
        connector_discovery=connector_discovery,
        model_client=model,
    )
    orchestrator = Orchestrator(
        settings=settings,
        repo=repo,
        memory=memory,
        registry=registry,
        connector_discovery=connector_discovery,
        connector_client=connector_client,
        policy=policy,
    )
    rt = Runtime(
        settings=settings,
        db=db,
        repo=repo,
        memory=memory,
        registry=registry,
        connector_discovery=connector_discovery,
        connector_client=connector_client,
        research=research,
        artifact_storage=artifact_storage,
        artifact_generator=artifact_generator,
        scheduler=scheduler,
        model=model,
        policy=policy,
        planner=planner,
        orchestrator=orchestrator,
        worker=None,  # type: ignore[arg-type]
    )
    worker = TaskWorker(rt)
    rt.worker = worker
    scheduler.set_wake_callback(worker.wake)
    orchestrator.set_wake_callback(worker.wake)
    return rt
