"""FastAPI Modular Monolith application factory and health endpoint."""

import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import Depends, FastAPI, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.identity.router import build_identity_router
from app.modules.incidents.router import router as incidents_router
from app.modules.intelligence.gemini_client import GoogleGeminiAnalyzer
from app.modules.intelligence.orchestrator import process_submitted_report
from app.modules.payments.router import build_payments_router
from app.modules.reporting.contracts import ReportSubmittedEvent
from app.modules.reporting.router import router as reporting_router
from app.modules.tenancy.contracts import list_user_org_memberships
from app.modules.tenancy.router import router as tenancy_router
from app.shared.config import Settings, get_settings
from app.shared.database import (
    check_database_health,
    get_db_session,
    get_session_factory,
)
from app.shared.errors import register_exception_handlers
from app.shared.events import EventBus
from app.shared.storage import get_storage_service

logger = logging.getLogger(__name__)


class HealthResponse(BaseModel):
    """Health check response matching docs/02-api-specification.md."""

    status: str
    database: str
    pgvector: str


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Ensure settings are loaded and validated before serving requests."""
    if not hasattr(app.state, "settings"):
        app.state.settings = get_settings()
    yield


def _wire_domain_events(event_bus: EventBus, cfg: Settings) -> None:
    async def handle_report_submitted(event: ReportSubmittedEvent) -> None:
        session_factory = get_session_factory()
        storage = get_storage_service(cfg)
        analyzer = GoogleGeminiAnalyzer(cfg)
        try:
            async with session_factory() as session:
                await process_submitted_report(
                    session=session,
                    report_id=event.report_id,
                    application_id=event.application_id,
                    storage=storage,
                    analyzer=analyzer,
                    settings=cfg,
                )
        except Exception:
            logger.exception("Unhandled error processing ReportSubmittedEvent %s", event.report_id)

    event_bus.subscribe(ReportSubmittedEvent, handle_report_submitted)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the PiCare AI FastAPI application."""
    cfg = settings or get_settings()

    app = FastAPI(
        title=cfg.app_name,
        version="0.1.0",
        lifespan=lifespan,
        docs_url=f"{cfg.api_v1_prefix}/docs",
        openapi_url=f"{cfg.api_v1_prefix}/openapi.json",
    )
    app.state.settings = cfg
    event_bus = EventBus()
    _wire_domain_events(event_bus, cfg)
    app.state.event_bus = event_bus
    app.state.org_membership_lookup = list_user_org_memberships

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[cfg.frontend_origin],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def attach_request_id(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        request_id = request.headers.get("X-Request-ID") or f"req_{uuid4().hex}"
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response

    register_exception_handlers(app)
    app.include_router(build_identity_router(cfg), prefix=cfg.api_v1_prefix)
    app.include_router(tenancy_router, prefix=cfg.api_v1_prefix)
    app.include_router(reporting_router, prefix=cfg.api_v1_prefix)
    app.include_router(incidents_router, prefix=cfg.api_v1_prefix)
    app.include_router(build_payments_router(cfg), prefix=cfg.api_v1_prefix)

    @app.get(
        f"{cfg.api_v1_prefix}/health",
        response_model=HealthResponse,
        status_code=status.HTTP_200_OK,
        tags=["system"],
    )
    async def health_check(
        session: AsyncSession = Depends(get_db_session),
    ) -> HealthResponse:
        """Report service, database, and pgvector extension readiness."""
        try:
            db_ok, pgvector_ok = await check_database_health(session)
        except Exception:
            logger.warning("Database health check failed", exc_info=True)
            return HealthResponse(
                status="degraded",
                database="disconnected",
                pgvector="unknown",
            )
        return HealthResponse(
            status="ok" if db_ok else "degraded",
            database="connected" if db_ok else "disconnected",
            pgvector="enabled" if pgvector_ok else "disabled",
        )

    return app


app = create_app()
