from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from contextlib import asynccontextmanager
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.logging import get_logger
from app.core.middleware import AuthMiddleware
from app.core.middleware_metrics import MetricsMiddleware
from app.core.middleware.security import SecurityHeadersMiddleware
from app.core.context import build_base_context
from app.core.exceptions import AppException
from app.core.metrics import model_ready
from app.core.cache.redis_cache import cache
from app.db.init_db import init_db
from app.api.routes import (
    pages_router, health_router, data_router, training_router,
    prediction_router, projects_router, audit_router, auth_router, admin_router
)
from app.api.routes.metrics import router as metrics_router
from app.repositories.model_repository import ModelRepository

logger = get_logger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting SellTime AI application...")
    logger.info(f"Data directory: {settings.data_dir}")
    logger.info(f"Models directory: {settings.models_dir}")
    logger.info(f"Database: {settings.database_url}")
    logger.info(f"Environment: {settings.environment}")

    await init_db()
    logger.info("Database initialized")

    await cache.connect()
    logger.info("Redis cache initialized")

    model_ready.set(1 if ModelRepository().exists() else 0)

    if settings.is_production():
        logger.info("Running in PRODUCTION mode")
        settings.validate_secrets()

    yield

    await cache.close()
    logger.info("Redis cache closed")
    logger.info("Shutting down SellTime AI application...")

def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_title,
        version=settings.app_version,
        lifespan=lifespan,
        docs_url="/docs" if not settings.is_production() else None,
        redoc_url="/redoc" if not settings.is_production() else None,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(MetricsMiddleware)
    app.add_middleware(AuthMiddleware)

    app.mount("/static", StaticFiles(directory=str(settings.static_dir)), name="static")

    app.include_router(pages_router)
    app.include_router(health_router, prefix="/api")
    app.include_router(data_router, prefix="/api")
    app.include_router(training_router, prefix="/api")
    app.include_router(prediction_router, prefix="/api")
    app.include_router(projects_router)
    app.include_router(audit_router)
    app.include_router(auth_router, prefix="/api")
    app.include_router(admin_router)
    app.include_router(metrics_router)

    templates = Jinja2Templates(directory=str(settings.templates_dir))

    @app.exception_handler(AppException)
    async def app_exception_handler(request: Request, exc: AppException):
        logger.warning(f"AppException: {exc.message} (status={exc.status_code})")

        if request.headers.get("accept") == "application/json" or request.url.path.startswith("/api/"):
            from fastapi.responses import JSONResponse
            return JSONResponse(
                status_code=exc.status_code,
                content={
                    "status": "error",
                    "message": exc.message,
                    "details": exc.details,
                }
            )

        context = await build_base_context(request)
        context["error_message"] = exc.message

        status_page = {
            404: "404.html",
            403: "403.html",
            401: "login.html",
        }.get(exc.status_code, "500.html")

        if exc.status_code == 401:
            return templates.TemplateResponse(
                request=request,
                name="login.html",
                context={
                    "request": request,
                    "title": "Вход | SellTime AI",
                    "error": exc.message,
                },
                status_code=401
            )

        return templates.TemplateResponse(
            request=request,
            name=status_page,
            context=context,
            status_code=exc.status_code
        )

    @app.exception_handler(404)
    async def not_found_handler(request: Request, exc: StarletteHTTPException):
        context = await build_base_context(request)
        return templates.TemplateResponse(
            request=request,
            name="404.html",
            context=context,
            status_code=404
        )

    @app.exception_handler(500)
    async def server_error_handler(request: Request, exc: Exception):
        logger.error(f"500 Error: {exc}")
        context = await build_base_context(request)
        return templates.TemplateResponse(
            request=request,
            name="500.html",
            context=context,
            status_code=500
        )

    @app.exception_handler(403)
    async def forbidden_handler(request: Request, exc: StarletteHTTPException):
        context = await build_base_context(request)
        return templates.TemplateResponse(
            request=request,
            name="403.html",
            context=context,
            status_code=403
        )

    logger.info("All routers registered")

    return app