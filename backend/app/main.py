"""FastAPI app. Locally: `uvicorn app.main:app --reload`. On Lambda: `app.main.handler`."""

from __future__ import annotations

import json
import logging
import sys
import time
from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from mangum import Mangum
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.config import Settings, get_settings
from app.routes import health, intake, translate

log = logging.getLogger("edurism.request")


def _configure_log() -> None:
    """One JSON object per line on stdout (CloudWatch on Lambda), whatever uvicorn configures."""
    if not log.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(logging.Formatter("%(message)s"))
        log.addHandler(handler)
        log.setLevel(logging.INFO)
        log.propagate = False


class RequestLogMiddleware:
    """Logs route, method, status, latency_ms (and `cached` when a route sets it).

    Never logs request or response bodies: they can contain learner input.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        start = time.perf_counter()
        status = 500  # if the app raises before responding, the server answers 500

        async def send_and_record(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, send_and_record)
        finally:
            log.info(json.dumps(_log_fields(scope, status, start)))


def _log_fields(scope: Scope, status: int, start: float) -> dict[str, Any]:
    route = scope.get("route")
    fields: dict[str, Any] = {
        # The route template, not the raw path, so arbitrary URLs don't end up in the logs.
        "route": getattr(route, "path", None) or "unmatched",
        "method": scope["method"],
        "status": status,
        "latency_ms": round((time.perf_counter() - start) * 1000, 1),
    }
    state = scope.get("state") or {}
    if "cached" in state:
        fields["cached"] = state["cached"]
    return fields


async def _bad_request(request: Request, exc: RequestValidationError) -> JSONResponse:
    # BUILD_PLAN 1.5 reserves 422 for "translation failed validation", so a malformed
    # request (including a bad lang code) is a plain 400.
    # Without `input` and `ctx`: they echo the request body, so a large body would come back
    # in full (and they can carry learner input).
    errors = [
        {k: v for k, v in err.items() if k not in ("input", "ctx", "url")} for err in exc.errors()
    ]
    return JSONResponse(status_code=400, content={"detail": jsonable_encoder(errors)})


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the app. Pass `settings` to override the environment (tests do)."""
    _configure_log()
    active = settings or get_settings()
    # Interactive docs and the OpenAPI schema only in local development (GIT_SHA unset).
    dev = active.git_sha == "dev"
    app = FastAPI(
        title="Edurism API",
        version=active.git_sha,
        docs_url="/docs" if dev else None,
        redoc_url="/redoc" if dev else None,
        openapi_url="/openapi.json" if dev else None,
    )
    if settings is not None:
        app.dependency_overrides[get_settings] = lambda: active

    app.include_router(health.router)
    app.include_router(translate.router)
    app.include_router(intake.router)
    app.add_exception_handler(RequestValidationError, _bad_request)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=active.cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["content-type"],
    )
    app.add_middleware(RequestLogMiddleware)  # added last = outermost, so it sees every request
    return app


app = create_app()
handler = Mangum(app, lifespan="off")
