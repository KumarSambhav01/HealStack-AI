import asyncio

from backend.app.core.config import settings
from backend.app.core.database import SessionLocal
from backend.app.monitoring.monitoring_service import MonitoringService


class MonitoringScheduler:
    """
    Runs one monitoring cycle at a fixed interval in the background.
    """

    _task = None

    @classmethod
    def start(cls):
        if cls._task is None or cls._task.done():
            cls._task = asyncio.create_task(cls._run_forever())

    @classmethod
    async def stop(cls):
        if cls._task is None:
            return

        cls._task.cancel()

        try:
            await cls._task
        except asyncio.CancelledError:
            pass

        cls._task = None

    @classmethod
    async def _run_forever(cls):

        while True:

            # Reading the CPU takes a full second, so the cycle runs in a
            # worker thread. Otherwise the whole API would pause with it.
            try:
                await asyncio.to_thread(cls._run_cycle)

            except Exception as e:
                print(f"[SCHEDULER ERROR] {e}")

            await asyncio.sleep(settings.MONITORING_INTERVAL_SECONDS)

    @staticmethod
    def _run_cycle():
        db = SessionLocal()

        try:
            result = MonitoringService.run_monitoring_cycle(db)

            print(
                f"[MONITORING] "
                f"Incidents Created: {result['incidents_created']} "
                f"Updated: {result['incidents_updated']} "
                f"Resolved: {result['incidents_resolved']}"
            )

        finally:
            db.close()
