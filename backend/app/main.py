"""FastAPI application entry point for AdPilot."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import get_settings
from app.core.database import ensure_database_exists
from app.routers.alerts import router as alerts_router
from app.routers.analytics import router as analytics_router
from app.routers.auth import router as auth_router
from app.routers.campaigns import router as campaigns_router
from app.routers.health import router as health_router
from app.routers.optimizer import router as optimizer_router
from app.routers.platforms import router as platforms_router
from app.routers.reports import router as reports_router
from app.routers.settings import router as settings_router
from app.utils.exceptions import (
    AuthenticationError,
    BadRequestError,
    ConflictError,
    DomainValidationError,
    RateLimitError,
    ResourceNotFoundError,
    ServiceUnavailableError,
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Run lightweight startup tasks without blocking if SQL Server is offline."""
    ensure_database_exists()
    yield


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    settings = get_settings()

    application = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="AdPilot – Advertising Campaign Management & Budget Optimizer API",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["Content-Disposition"],
    )

    @application.exception_handler(ResourceNotFoundError)
    async def handle_not_found(_request: Request, exc: ResourceNotFoundError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"detail": str(exc)},
        )

    @application.exception_handler(DomainValidationError)
    async def handle_domain_validation(
        _request: Request, exc: DomainValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={"detail": str(exc)},
        )

    @application.exception_handler(AuthenticationError)
    async def handle_authentication_error(
        _request: Request, exc: AuthenticationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"detail": str(exc)},
            headers={"WWW-Authenticate": "Bearer"},
        )

    @application.exception_handler(ConflictError)
    async def handle_conflict_error(_request: Request, exc: ConflictError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"detail": str(exc)},
        )

    @application.exception_handler(BadRequestError)
    async def handle_bad_request(_request: Request, exc: BadRequestError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"detail": str(exc)},
        )

    @application.exception_handler(RateLimitError)
    async def handle_rate_limit(_request: Request, exc: RateLimitError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            content={"detail": str(exc)},
        )

    @application.exception_handler(ServiceUnavailableError)
    async def handle_service_unavailable(
        request: Request, exc: ServiceUnavailableError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"detail": str(exc)},
            headers=_cors_headers(request),
        )

    def _cors_headers(request: Request) -> dict[str, str]:
        origin = request.headers.get("origin")
        allowed = settings.cors_origins_list
        if origin and (origin in allowed or "*" in allowed):
            return {
                "Access-Control-Allow-Origin": origin,
                "Access-Control-Allow-Credentials": "true",
                "Vary": "Origin",
            }
        return {}

    @application.exception_handler(SQLAlchemyError)
    async def handle_database_error(request: Request, _exc: SQLAlchemyError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "detail": (
                    "Database service is currently unavailable. Check your .env database "
                    "configuration and ensure Alembic migrations have been applied."
                )
            },
            headers=_cors_headers(request),
        )

    @application.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, _exc: Exception) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "An unexpected internal server error occurred."},
            headers=_cors_headers(request),
        )

    application.include_router(health_router, prefix=settings.API_V1_PREFIX)
    application.include_router(auth_router, prefix=settings.API_V1_PREFIX)
    application.include_router(campaigns_router, prefix=settings.API_V1_PREFIX)
    application.include_router(analytics_router, prefix=settings.API_V1_PREFIX)
    application.include_router(optimizer_router, prefix=settings.API_V1_PREFIX)
    application.include_router(alerts_router, prefix=settings.API_V1_PREFIX)
    application.include_router(reports_router, prefix=settings.API_V1_PREFIX)
    application.include_router(settings_router, prefix=settings.API_V1_PREFIX)
    application.include_router(platforms_router, prefix=settings.API_V1_PREFIX)

    @application.get("/", tags=["Root"])
    def root() -> dict[str, str]:
        return {
            "service": settings.APP_NAME,
            "message": "AdPilot API is running.",
            "health_endpoint": f"{settings.API_V1_PREFIX}/health",
            "docs_url": "/docs",
        }

    return application


app = create_app()
