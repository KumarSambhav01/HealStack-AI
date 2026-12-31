"""
Test scenarios: controlled problems for trying out or demonstrating healing.
"""
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.healing import temp_files
from backend.app.monitoring.scheduler import MonitoringScheduler
from backend.app.monitoring.temp_folder_check import check_temp_folder
from backend.app.monitoring.watchdog import stall_limit_seconds
from backend.app.services.incident_service import report_incident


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
    "temp-files": fill_temp_folder,
    "monitoring": pause_monitoring,
    "service": fail_test_service
}
