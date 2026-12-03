"""
main.py - Main Application Factory and Setup.

Initializes FastAPI, mounts CORS middleware, registers centralized
error handlers, and connects API routers.
"""

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.app.api.v1.api import api_router
from backend.app.api.v1.endpoints import (
    admin,
    auth,
    availability,
    database,
    health,
    locations,
    parking,
    payments,
    users,
    vision,
    websocket as ws_endpoints,
)
from backend.app.core.config import settings
from backend.app.core.errors import register_exception_handlers
from backend.app.core.logging import logger
from backend.app.db.init_db import init_db
from backend.app.db.session import SessionLocal, engine
from backend.app.services.availability_service import availability_service
from backend.app.services.vision_service import vision_service
from backend.app.services.websocket_manager import connection_manager


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application startup and shutdown lifecycle management."""
    logger.info("Starting up %s (version: %s)...", settings.PROJECT_NAME, settings.VERSION)
    logger.info("Environment: %s | Debug: %s", settings.ENVIRONMENT, settings.DEBUG)
    logger.info("API Documentation available at: http://%s:%d%s", settings.HOST, settings.PORT, settings.DOCS_URL)

    # 1. Initialize database tables and synchronize initial facility records
    try:
        db = SessionLocal()
        try:
            init_db(db)
        finally:
            db.close()
    except Exception as exc:
        logger.error("Database startup initialization error: %s", exc)

    # 2. Wire event loop and vision on_detection callback
    loop = asyncio.get_running_loop()
    connection_manager.set_event_loop(loop)
    vision_service.set_on_detection_callback(
        lambda lot_id: connection_manager.notify_lot_changed_threadsafe(lot_id, availability_service)
    )

    # 3. Launch background WebSocket availability broadcaster loop
    broadcaster_task = asyncio.create_task(
        connection_manager.background_broadcaster_loop(availability_service)
    )

    yield

    logger.info("Shutting down %s...", settings.PROJECT_NAME)
    # 3. Gracefully stop background broadcaster task
    broadcaster_task.cancel()
    try:
        await broadcaster_task
    except asyncio.CancelledError:
        pass

    # 4. Ensure vision worker is gracefully stopped on app shutdown
    if vision_service.is_worker_running:
        vision_service.stop_worker()

    # 5. Clean up database connection pool
    try:
        engine.dispose()
    except Exception:
        pass


def create_application() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    app = FastAPI(
        title=settings.PROJECT_NAME,
        version=settings.VERSION,
        openapi_url=settings.OPENAPI_URL,
        docs_url=settings.DOCS_URL,
        redoc_url=settings.REDOC_URL,
        description=(
            "PARKIT Smart Parking Management System — Backend Foundation API.\n\n"
            "Provides health diagnostics, modular routing, and CORS support for web dashboards."
        ),
        lifespan=lifespan,
    )

    # 1. Configure CORS Middleware (supports localhost + configured FRONTEND_ORIGIN + Tailscale *.ts.net)
    cors_origins = [str(origin) for origin in settings.BACKEND_CORS_ORIGINS] if settings.BACKEND_CORS_ORIGINS else []
    if settings.FRONTEND_ORIGIN and settings.FRONTEND_ORIGIN not in cors_origins:
        cors_origins.append(settings.FRONTEND_ORIGIN)
    if not cors_origins:
        cors_origins = ["*"]

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_origin_regex=r"^https?://((localhost|127\.0\.0\.1)(:\d+)?|[a-zA-Z0-9-]+\.[a-zA-Z0-9-]+\.ts\.net(:\d+)?)$",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 2. Register Centralized Exception Handlers
    register_exception_handlers(app)

    # 3. Mount Health Check, Database, Parking, Vision, Availability, Payments & Compatibility endpoints directly under /api
    app.include_router(health.router, prefix="/api")
    app.include_router(database.router, prefix="/api")
    app.include_router(parking.router, prefix="/api")
    app.include_router(vision.router, prefix="/api")
    app.include_router(availability.router, prefix="/api")
    app.include_router(payments.router, prefix="/api")
    app.include_router(locations.router, prefix="/api")
    app.include_router(auth.router, prefix="/api")
    app.include_router(users.router, prefix="/api")
    app.include_router(admin.router, prefix="/api")

    # 4. Mount Versioned API Routes (/api/v1)
    app.include_router(api_router, prefix=settings.API_V1_STR)

    # 5. Mount WebSocket Endpoints (/ws/parking/{lot_id})
    app.include_router(ws_endpoints.router)

    # 6. Mount Frontend Static Dashboard
    frontend_dir = Path(__file__).resolve().parent.parent.parent / "frontend"
    if frontend_dir.is_dir():
        app.mount("/static", StaticFiles(directory=str(frontend_dir)), name="frontend_static")

        @app.get("/dashboard", tags=["Dashboard"], summary="Live Parking Availability Dashboard")
        def get_dashboard_page():
            """Serve the live real-time parking availability HTML dashboard."""
            index_file = frontend_dir / "index.html"
            if index_file.is_file():
                return FileResponse(index_file)
            return {"error": "Dashboard template not found"}

    # 7. Service Root Information
    @app.get("/", tags=["Root"])
    def root():
        """Root service metadata and discovery."""
        return {
            "service": settings.PROJECT_NAME,
            "version": settings.VERSION,
            "status": "online",
            "environment": settings.ENVIRONMENT,
            "documentation": settings.DOCS_URL,
            "health_check": "/api/health",
            "dashboard": "/dashboard",
            "websocket_endpoint": "/ws/parking/{lot_id}",
        }

    return app


app = create_application()
