import asyncio
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse

from backend.app.api.account import router as account_router
from backend.app.api.auth import router as auth_router
from backend.app.api.computers import agent_router
from backend.app.api.computers import router as computer_router
from backend.app.api.endpoints import router as endpoint_router
from backend.app.api.incidents import router as incident_router
from backend.app.api.monitoring import router as monitoring_router
from backend.app.api.anomalies import router as anomaly_router
from backend.app.api.healing import router as healing_router
from backend.app.api.containers import router as container_router
from backend.app.api.system import router as system_router
from backend.app.api.users import router as user_router

from backend.app.core.config import settings
from backend.app.core.database import SessionLocal
from backend.app.core.init_db import init_db
from backend.app.core.security import comes_from_website, require_admin

from backend.app.healing.auto_healer import AutoHealer

from backend.app.monitoring.alert_sender import AlertSender
from backend.app.monitoring.cleaner import Cleaner
from backend.app.monitoring.container_watcher import ContainerWatcher
from backend.app.monitoring.endpoint_checker import EndpointChecker
from backend.app.monitoring.scheduler import MonitoringScheduler
from backend.app.monitoring.watchdog import MonitoringWatchdog

from backend.app.services.healing_service import recover_interrupted_actions

# About the computer HealStack runs on
SERVER_LOOPS = [
    MonitoringScheduler,
    MonitoringWatchdog,
    ContainerWatcher,
    AutoHealer
]

BACKGROUND_LOOPS = [
    *(SERVER_LOOPS if settings.MONITOR_THIS_SERVER else []),
    EndpointChecker,
    AlertSender,
    Cleaner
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


@app.middleware("http")
async def only_from_website(request: Request, call_next):
    if not comes_from_website(request):
        return JSONResponse({"detail": "Use the website"}, status_code=403)
    return await call_next(request)


# These check the caller themselves
app.include_router(auth_router)
app.include_router(agent_router)
app.include_router(endpoint_router)
app.include_router(account_router)

# Everything about the computer HealStack runs on is only for its owners
for router in (
    computer_router,
    user_router,
    incident_router,
    monitoring_router,
    anomaly_router,
    healing_router,
    container_router,
    system_router
):
    app.include_router(router, dependencies=[Depends(require_admin)])


@app.get("/")
async def root():
    return {
        "message": f"{settings.PROJECT_NAME} Backend Running Successfully"
    }


# Services that watch or wake up a site often ask with HEAD.
@app.head("/health", include_in_schema=False)
@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": settings.PROJECT_NAME,
        "version": settings.PROJECT_VERSION
    }
