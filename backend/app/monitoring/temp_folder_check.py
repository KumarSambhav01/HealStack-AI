from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.healing import temp_files
from backend.app.services.incident_service import (
    report_incident,
    resolve_open_incidents
)


def check_temp_folder(db: Session):
    """
    Open an incident while HealStack's temporary folder is over its limit.
    Returns (new incidents, resolved incidents).
    """
    size = temp_files.folder_size_mb()
    limit = settings.TEMP_FOLDER_LIMIT_MB

    if size <= limit:
        return 0, resolve_open_incidents(db, ["TEMP_FILES"])

    _, is_new = report_incident(db, {
        "incident_type": "TEMP_FILES",
        "title": "Too many temporary files",
        "description": (
            f"The temporary folder holds {size:.0f} MB. "
            f"The limit is {limit} MB."
        ),
        "severity": "MEDIUM"
    })

    return int(is_new), 0
