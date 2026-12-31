"""
The healing decision rules: which action may run for which incident.

An incident type that is not listed here has no safe automatic action,
so it stays open for a person to deal with.
"""
from typing import Optional

CLEAR_TEMP_FILES = "clear_temp_files"
RESTART_MONITOR = "restart_monitor"
RESTART_SERVICE = "restart_service"
RESTART_CONTAINER = "restart_container"

ACTION_FOR_INCIDENT = {
    "TEMP_FILES": CLEAR_TEMP_FILES,
    "DISK": CLEAR_TEMP_FILES,
    "MONITOR_STALLED": RESTART_MONITOR,
    "SERVICE_DOWN": RESTART_SERVICE,
    "CONTAINER_DOWN": RESTART_CONTAINER
}

# After this many attempts that did not help, a person has to step in.
MAX_FAILED_ATTEMPTS = 3


def recommend_action(incident_type: str) -> Optional[str]:
    return ACTION_FOR_INCIDENT.get(incident_type)
