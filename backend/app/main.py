import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api.incidents import router as incident_router
from backend.app.api.monitoring import router as monitoring_router
from backend.app.api.anomalies import router as anomaly_router
from backend.app.api.healing import router as healing_router
from backend.app.api.containers import router as container_router

from backend.app.core.config import settings
from backend.app.core.database import SessionLocal
from backend.app.core.init_db import init_db

from backend.app.healing.auto_healer import AutoHealer

from backend.app.monitoring.container_watcher import ContainerWatcher
from backend.app.monitoring.scheduler import MonitoringScheduler
from backend.app.monitoring.watchdog import MonitoringWatchdog

from backend.app.services.healing_service import recover_interrupted_actions

BACKGROUND_LOOPS = [
    MonitoringScheduler,
    MonitoringWatchdog,
    ContainerWatcher,
    AutoHealer
]


def prepare():
    init_db()

    with SessionLocal() as db:
        recover_interrupted_actions(db)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await asyncio.to_thread(prepare)

    for loop in BACKGROUND_LOOPS:
        loop.start()

    yield

    for loop in reversed(BACKGROUND_LOOPS):
        await loop.stop()


app = FastAPI(
    title=settings.PROJECT_NAME,
    description="AI-Powered Autonomous Self-Healing Platform",
    version=settings.PROJECT_VERSION,
    lifespan=lifespan
)


# Register Routers
app.include_router(incident_router)
app.include_router(monitoring_router)
app.include_router(anomaly_router)
app.include_router(healing_router)
app.include_router(container_router)


# CORS Configuration: only the frontend may call the API from a browser
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    return {
        "message": f"{settings.PROJECT_NAME} Backend Running Successfully"
    }


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": settings.PROJECT_NAME,
        "version": settings.PROJECT_VERSION
    }
