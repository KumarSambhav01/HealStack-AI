"""
Test scenarios: controlled problems for trying out or demonstrating healing.
"""
import subprocess
import sys

import psutil
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.healing import containers, temp_files
from backend.app.monitoring import process_snapshot
from backend.app.monitoring.scheduler import MonitoringScheduler
from backend.app.monitoring.temp_folder_check import check_temp_folder
from backend.app.monitoring.watchdog import stall_limit_seconds
from backend.app.services.incident_service import report_incident


class ScenarioError(Exception):
    """The test can't be started right now."""


# Long enough to be seen by at least one reading, which are a minute apart.
CPU_TEST_SECONDS = 90

CPU_TEST_CODE = (
    "import time\n"
    f"end = time.monotonic() + {CPU_TEST_SECONDS}\n"
    "while time.monotonic() < end: pass"
)


def _start_busy_process():
    # In a virtual environment on Windows, python.exe only starts the real
    # Python. Starting that one directly gives the right process id.
    python = getattr(sys, "_base_executable", None) or sys.executable
    process = subprocess.Popen(
        [python, "-I", "-c", CPU_TEST_CODE],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )

    # Lowest priority, so the computer stays usable during the test.
    psutil.Process(process.pid).nice(
        psutil.IDLE_PRIORITY_CLASS if sys.platform == "win32" else 19
    )
    return process


_busy_processes = []


def stress_cpu(db: Session) -> str:
    if any(process.poll() is None for process in _busy_processes):
        raise ScenarioError("The CPU test is already running.")

    _busy_processes[:] = [
        _start_busy_process() for _ in range(psutil.cpu_count())
    ]
    process_snapshot.cpu_test_pids.clear()
    process_snapshot.cpu_test_pids.update(p.pid for p in _busy_processes)

    return (
        f"Every CPU core is busy for {CPU_TEST_SECONDS} seconds. HealStack "
        "should notice with its next reading, within a minute."
    )


def crash_demo_container(db: Session) -> str:
    try:
        demo = containers.get(containers.DEMO_CONTAINER)
        if demo.state != "running":
            raise ScenarioError("The demo container is already down.")
        containers.crash_demo()
    except containers.DockerUnavailable:
        raise ScenarioError("Can't reach Docker. Start Docker Desktop first.")
    except containers.ContainerNotManaged:
        raise ScenarioError(
            "The demo container does not exist yet. Create it with "
            "docker compose up -d in the project folder."
        )
    return (
        "The demo container has crashed. HealStack should notice by itself "
        "within about 10 seconds."
    )


def fill_temp_folder(db: Session) -> str:
    temp_files.fill_for_test(settings.TEMP_FOLDER_LIMIT_MB)
    check_temp_folder(db)
    return (
        "The temporary folder is now over its limit "
        "and an incident is open."
    )


def pause_monitoring(db: Session) -> str:
    MonitoringScheduler.pause_from_thread()
    minutes = round(stall_limit_seconds() / 60)
    return (
        "Monitoring is paused. HealStack should notice and open an incident "
        f"in about {minutes} to {minutes + 1} minutes."
    )


def fail_test_service(db: Session) -> str:
    report_incident(db, {
        "incident_type": "SERVICE_DOWN",
        "title": "Test service is down",
        "description": "Created as a test. No real service is affected.",
        "severity": "LOW"
    })
    return "An incident for a pretend service is open."


SCENARIOS = {
    "cpu": stress_cpu,
    "container": crash_demo_container,
    "temp-files": fill_temp_folder,
    "monitoring": pause_monitoring,
    "service": fail_test_service
}
