from sqlalchemy.orm import Session

from backend.app.core.database import SessionLocal
from backend.app.healing import containers
from backend.app.monitoring.background_loop import BackgroundLoop
from backend.app.services.incident_service import (
    close_incidents_for_missing_targets,
    report_incident,
    resolve_open_incidents
)

CONTAINER_DOWN = "CONTAINER_DOWN"


def check_containers(db: Session):
    """
    Open an incident for each managed container that is down, and resolve it
    when the container works again.
    """
    managed = containers.list_managed()

    for container in managed:
        if container.problem:
            report_incident(db, {
                "incident_type": CONTAINER_DOWN,
                "target": container.name,
                "title": f"Container {container.name} is down",
                "description": f"It {container.problem}.",
                "severity": "HIGH"
            })
        elif container.is_working:
            resolve_open_incidents(db, [CONTAINER_DOWN], container.name)

    close_incidents_for_missing_targets(
        db,
        CONTAINER_DOWN,
        [container.name for container in managed]
    )


class ContainerWatcher(BackgroundLoop):
    """
    Looks at the managed containers every few seconds.
    """

    _docker_was_available = True

    @staticmethod
    def interval_seconds():
        return 10

    @staticmethod
    def _run_cycle():
        try:
            with SessionLocal() as db:
                check_containers(db)

            ContainerWatcher._docker_was_available = True

        except containers.DockerUnavailable as e:
            # Say it once, not every 10 seconds. Nothing is known about the
            # containers now, so no incident is opened or resolved.
            if ContainerWatcher._docker_was_available:
                print(f"[CONTAINERS] {e}")

            ContainerWatcher._docker_was_available = False
