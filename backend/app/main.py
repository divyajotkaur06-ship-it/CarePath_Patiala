"""FastAPI application factory."""

from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api.routes import admin, auth, guidance, hospitals, operations, staff
from app.core.config import get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging, log_event
from app.db.session import get_engine

logger = logging.getLogger("app")

API_PREFIX = "/api/v1"


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    settings.resolved_jwt_secret()  # fail fast / create dev secret before first request
    log_event(logger, "app.startup", environment=settings.environment,
              database="sqlite" if settings.is_sqlite else settings.database_url.split(":", 1)[0],
              demo_mode=settings.demo_mode, llm_provider=settings.guidance_llm_provider)
    yield
    log_event(logger, "app.shutdown")


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)
    app = FastAPI(
        title="CarePath Patiala API",
        version="1.0.0",
        description=(
            "Healthcare navigation, hospital discovery, appointment booking and digital queue API for the "
            "Patiala area. Guidance is non-diagnostic navigation support, not medical advice."
        ),
        lifespan=lifespan,
        docs_url=f"{API_PREFIX}/docs",
        openapi_url=f"{API_PREFIX}/openapi.json",
        swagger_ui_oauth2_redirect_url=None,
        redoc_url=None,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.middleware("http")
    async def request_log(request: Request, call_next):
        started = time.perf_counter()
        response = await call_next(request)
        # Path only: query strings can contain search text and are not logged.
        log_event(logger, "http.request", method=request.method, path=request.url.path,
                  status=response.status_code, ms=round((time.perf_counter() - started) * 1000, 1))
        return response

    register_exception_handlers(app)

    api = APIRouter(prefix=API_PREFIX)
    api.include_router(auth.router)
    api.include_router(guidance.router)
    api.include_router(hospitals.router)
    api.include_router(operations.doctors)
    api.include_router(operations.slots)
    api.include_router(operations.appointments)
    api.include_router(operations.checkin)
    api.include_router(operations.queues)
    api.include_router(staff.router)
    api.include_router(admin.router)

    @api.get("/health", tags=["meta"])
    def health() -> dict:
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        return {"status": "ok", "demo_mode": settings.demo_mode, "timezone": settings.app_timezone}

    app.include_router(api)
    return app


app = create_app()
