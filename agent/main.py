"""Orbit FastAPI application entry point."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Any, Optional

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from .api.middleware import SecurityHeadersMiddleware, configure_logging
from .api.routes import (
    agent as agent_routes,
    artifacts as artifact_routes,
    auth as auth_routes,
    integrations as integration_routes,
    internal as internal_routes,
    memory as memory_routes,
    projects as project_routes,
    schedules as schedule_routes,
    tasks as task_routes,
)
from .config import Settings
from .errors import ErrorCode, OrbitError
from .runtime import build_runtime
from .utils import truncate

log = logging.getLogger("orbit.main")


def create_app(settings: Optional[Settings] = None) -> FastAPI:
    settings = settings or Settings()
    configure_logging(logging.DEBUG if settings.app_env == "development" else logging.INFO)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        rt = build_runtime(settings)
        app.state.rt = rt
        await rt.worker.start()
        log.info("Orbit runtime started version=%s env=%s", settings.version, settings.app_env)
        try:
            yield
        finally:
            await rt.worker.stop()
            rt.db.close()
            log.info("Orbit runtime stopped")

    docs_enabled = settings.app_env != "production"
    app = FastAPI(
        title="Orbit API",
        description="Orbit personal operating agent API",
        version=settings.version,
        lifespan=lifespan,
        docs_url="/api/docs" if docs_enabled else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if docs_enabled else None,
    )
    app.state.settings = settings

    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
        allow_headers=[
            "Content-Type",
            "Accept",
            "X-CSRF-Token",
            "Last-Event-ID",
            "X-Orbit-Internal",
        ],
    )

    # ------------------------------------------------------- error handling
    @app.exception_handler(OrbitError)
    async def handle_orbit_error(request: Request, exc: OrbitError):
        if exc.status_code >= 500:
            log.error(
                "Request failed path=%s code=%s status=%s",
                request.url.path,
                exc.code.value,
                exc.status_code,
            )
        return JSONResponse(status_code=exc.status_code, content=exc.to_dict())

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, exc: RequestValidationError):
        details = []
        for err in exc.errors()[:10]:
            loc = ".".join(str(p) for p in err.get("loc", []) if p not in ("body", "query", "path"))
            details.append({"field": loc[:120], "message": truncate(str(err.get("msg", "invalid")), 180)})
        return JSONResponse(
            status_code=422,
            content={
                "code": ErrorCode.VALIDATION_ERROR.value,
                "message": "Request validation failed.",
                "retryable": False,
                "details": details,
            },
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_error(request: Request, exc: StarletteHTTPException):
        mapping = {
            401: ErrorCode.UNAUTHORIZED,
            403: ErrorCode.FORBIDDEN,
            404: ErrorCode.NOT_FOUND,
            405: ErrorCode.VALIDATION_ERROR,
            409: ErrorCode.CONFLICT,
            429: ErrorCode.TASK_LIMIT_REACHED,
        }
        code = mapping.get(exc.status_code, ErrorCode.INTERNAL_ERROR if exc.status_code >= 500 else ErrorCode.VALIDATION_ERROR)
        detail = exc.detail if isinstance(exc.detail, str) else "Request failed."
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "code": code.value,
                "message": truncate(detail, 240),
                "retryable": False,
            },
        )

    @app.exception_handler(Exception)
    async def handle_unhandled(request: Request, exc: Exception):
        log.error(
            "Unhandled exception path=%s type=%s", request.url.path, type(exc).__name__
        )
        return JSONResponse(
            status_code=500,
            content={
                "code": ErrorCode.INTERNAL_ERROR.value,
                "message": "An unexpected error occurred.",
                "retryable": False,
            },
        )

    # --------------------------------------------------------------- routers
    app.include_router(agent_routes.health_router)
    app.include_router(auth_routes.router)
    app.include_router(project_routes.router)
    app.include_router(task_routes.router)
    app.include_router(memory_routes.router)
    app.include_router(artifact_routes.router)
    app.include_router(schedule_routes.router)
    app.include_router(integration_routes.router)
    app.include_router(agent_routes.agent_router)
    app.include_router(internal_routes.router)
    return app


app = create_app()
