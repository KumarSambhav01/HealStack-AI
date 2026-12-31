"""
The allowlist of healing actions. Each name maps to one Python function.
Nothing here runs a shell command or accepts text from a request.
"""
import time
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional

from backend.app.core.config import settings
from backend.app.healing import containers, temp_files
from backend.app.healing.policy import (
    CLEAR_TEMP_FILES,
    RESTART_CONTAINER,
    RESTART_MONITOR,
    RESTART_SERVICE
)
from backend.app.monitoring.scheduler import MonitoringScheduler


@dataclass
class ActionRun:
    """The target, the time limit and the log of one execution."""

    # Taken from the incident, never from a request.
    target: Optional[str] = None
    deadline: float = field(
        default_factory=lambda: (
            time.monotonic() + settings.HEALING_TIMEOUT_SECONDS
        )
    )
    logs: List[str] = field(default_factory=list)

    def log(self, message: str):
        self.logs.append(message)

    def seconds_left(self) -> float:
        return max(self.deadline - time.monotonic(), 0)

    def check_time(self):
        if self.seconds_left() == 0:
            raise TimeoutError(
                f"Stopped after {settings.HEALING_TIMEOUT_SECONDS} seconds"
            )


@dataclass(frozen=True)
class Action:
    execute: Callable[[ActionRun], None]
    is_simulated: bool = False


def clear_temp_files(run: ActionRun):
    deleted, freed_mb, kept = temp_files.delete_old_files(
        settings.TEMP_FILE_MIN_AGE_SECONDS,
        run.check_time
    )
    run.log(f"Deleted {deleted} old temporary files ({freed_mb:.0f} MB).")

    if kept:
        run.log(f"Kept {kept} files that are new or in use.")


def restart_monitor(run: ActionRun):
    MonitoringScheduler.restart_from_thread(run.seconds_left())
    run.log("Restarted the monitoring loop.")


def restart_service(run: ActionRun):
    run.log("Simulated a service restart. No real service was touched.")


def restart_container(run: ActionRun):
    containers.restart(run.target)
    run.log(f"Restarted the container {run.target}.")


ACTIONS: Dict[str, Action] = {
    CLEAR_TEMP_FILES: Action(clear_temp_files),
    RESTART_MONITOR: Action(restart_monitor),
    RESTART_SERVICE: Action(restart_service, is_simulated=True),
    RESTART_CONTAINER: Action(restart_container)
}
