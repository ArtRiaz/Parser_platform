"""Proforma Parser FastAPI Application."""

from contextlib import asynccontextmanager
from pathlib import Path

import sentry_sdk
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from prometheus_client import make_asgi_app
from sentry_sdk.integrations.fastapi import FastApiIntegration
from sentry_sdk.integrations.sqlalchemy import SqlalchemyIntegration

from app.api.v1.router import api_router
from app.api.middleware.logging import LoggingMiddleware
from app.api.middleware.error_handler import ErrorHandlerMiddleware  # ✅ Добавлен!
from app.api.middleware.rate_limiter import RateLimiterMiddleware
from app.core.config import get_settings
from app.utils.logger import get_logger  # ✅ Исправлен импорт!
from app.version import __version__

settings = get_settings()
logger = get_logger(__name__)  # ✅ Используем get_logger!

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

# ============================================================
#   Sentry initialization
# ============================================================

if settings.SENTRY_DSN:
    sentry_sdk.init(
        dsn=settings.SENTRY_DSN,
        environment=settings.ENVIRONMENT,
        integrations=[
            FastApiIntegration(),
            SqlalchemyIntegration(),
        ],
        traces_sample_rate=0.1,
        profiles_sample_rate=0.1,
    )
    logger.info("Sentry initialized")


# ============================================================
#   Application Lifespan
# ============================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events."""
    
    # ==================== Startup ====================
    logger.info(
        f"Starting {settings.PROJECT_NAME} v{__version__}",
        extra={
            "environment": settings.ENVIRONMENT,
            "version": __version__,
        }
    )

    # Initialize cache (Redis)
    from app.core.cache import init_cache
    await init_cache()
    logger.info("Cache initialized")

    # TODO: Initialize database connection pool if needed
    # TODO: Initialize ML models if needed
    # TODO: Warmup services

    yield

    # ==================== Shutdown ====================
    logger.info("Shutting down application")
    
    # Close cache
    from app.core.cache import close_cache
    await close_cache()
    logger.info("Cache closed")

    # TODO: Close database connections
    # TODO: Cleanup resources


# ============================================================
#   Create FastAPI Application
# ============================================================

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=__version__,
    description="Intelligent Proforma Parser with AI Recognition",
    docs_url="/api/docs" if settings.ENVIRONMENT != "production" else None,
    redoc_url="/api/redoc" if settings.ENVIRONMENT != "production" else None,
    openapi_url="/api/openapi.json" if settings.ENVIRONMENT != "production" else None,
    lifespan=lifespan,
)


# ============================================================
#   Static Files & Test UI
# ============================================================

# Ensure static directory exists
STATIC_DIR.mkdir(parents=True, exist_ok=True)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/ui", include_in_schema=False)
async def admin_ui():
    """Simple Web UI for internal testing."""
    index_file = STATIC_DIR / "index.html"
    
    if not index_file.exists():
        return JSONResponse(
            status_code=404,
            content={"detail": "UI not available"}
        )
    
    return FileResponse(index_file)


# ============================================================
#   Middleware Setup
# ============================================================

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# GZip Middleware
app.add_middleware(GZipMiddleware, minimum_size=1000)

# Custom Middlewares (order matters!)
# 1. Logging - first to log everything
app.add_middleware(LoggingMiddleware)

# 2. Error Handler - to catch and format errors
app.add_middleware(ErrorHandlerMiddleware)  # ✅ Добавлен!

# 3. Rate Limiter - to limit requests
app.add_middleware(
    RateLimiterMiddleware,
    calls=100,
    period=60,
    excluded_paths=["/health", "/metrics", "/api/docs", "/api/redoc", "/api/openapi.json"]
)


# ============================================================
#   Prometheus Metrics
# ============================================================

metrics_app = make_asgi_app()
app.mount("/metrics", metrics_app)


# ============================================================
#   Exception Handlers
# ============================================================

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request, 
    exc: RequestValidationError
) -> JSONResponse:
    """Handle Pydantic validation errors."""
    
    logger.warning(
        "Validation error",
        extra={
            "path": request.url.path,
            "errors": exc.errors(),
        }
    )
    
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "error": {
                "code": "VALIDATION_ERROR",
                "message": "Request validation failed",
                "details": exc.errors(),
            }
        },
    )


@app.exception_handler(Exception)
async def general_exception_handler(
    request: Request, 
    exc: Exception
) -> JSONResponse:
    """Handle uncaught exceptions."""
    
    logger.error(
        "Unhandled exception",
        exc_info=True,
        extra={
            "path": request.url.path,
            "method": request.method,
            "error": str(exc),
        }
    )
    
    # In production, don't expose internal error details
    message = (
        "Internal server error" 
        if settings.ENVIRONMENT == "production" 
        else f"Internal server error: {str(exc)}"
    )
    
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": {
                "code": "INTERNAL_ERROR",
                "message": message,
            }
        },
    )


# ============================================================
#   Include API Router
# ============================================================

app.include_router(api_router, prefix=settings.API_V1_PREFIX)

logger.info(
    f"API router mounted at {settings.API_V1_PREFIX}",
    extra={"prefix": settings.API_V1_PREFIX}
)


# ============================================================
#   Root Endpoints
# ============================================================

@app.get("/health", tags=["Health"])
async def health_check():
    """
    Quick health check endpoint.
    
    For detailed health check, use /api/v1/health/detailed
    """
    return {
        "status": "healthy",
        "version": __version__,
        "environment": settings.ENVIRONMENT,
    }


@app.get("/", tags=["Root"])
async def root():
    """Root endpoint with API information."""
    return {
        "message": f"Welcome to {settings.PROJECT_NAME}",
        "version": __version__,
        "environment": settings.ENVIRONMENT,
        "docs": "/api/docs" if settings.ENVIRONMENT != "production" else None,
        "api_prefix": settings.API_V1_PREFIX,
    }


# ============================================================
#   Run Application (Development)
# ============================================================

if __name__ == "__main__":
    import uvicorn

    logger.info("Starting application in development mode")
    
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.ENVIRONMENT == "development",
        log_level="info",
        access_log=True,
    )


