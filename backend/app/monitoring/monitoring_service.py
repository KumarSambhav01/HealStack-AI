from typing import Optional

from sqlalchemy.orm import Session

from backend.app.models.computer import LOCAL_COMPUTER_ID
from backend.app.monitoring.metrics_collector import MetricsCollector
from backend.app.monitoring.health_checker import HealthChecker
from backend.app.monitoring.incident_generator import IncidentGenerator
from backend.app.monitoring.temp_folder_check import check_temp_folder

from backend.app.services.anomaly_detection_service import (
    run_anomaly_detection
)

from backend.app.services.incident_service import (
    report_incident,
    resolve_recovered_incidents
)

from backend.app.services.monitoring_metric_service import (
    create_monitoring_metric
)


class MonitoringService:
    """
    Main orchestration service for monitoring.
    """

    @staticmethod
    def run_monitoring_cycle(db: Session):
        """One cycle for the computer HealStack itself runs on."""
        metrics = MetricsCollector.collect_metrics()

        result = MonitoringService.process_reading(db, metrics)

        # HealStack's own temporary folder exists only here
        temp_created, temp_resolved = check_temp_folder(db)

        result["incidents_created"] += temp_created
        result["incidents_resolved"] += temp_resolved

        return result

    @staticmethod
    def process_reading(
        db: Session,
        metrics: dict,
        computer_id: int = LOCAL_COMPUTER_ID,
        programs: Optional[dict] = None
    ):
        """
        Everything that happens with a new reading, no matter which computer
        it is from. programs: its busiest programs, sent by an agent.
        """
        # Step 1: Store metrics in database
        create_monitoring_metric(db, metrics, computer_id)

        # Step 2: Look for unusual readings, before incidents are opened, so
        # that the search for a cause can use them. A failure in here must
        # not stop the monitoring.
        try:
            run_anomaly_detection(db, computer_id)
        except Exception as e:
            db.rollback()
            print(f"[ANOMALY DETECTOR ERROR] {e}")

        # Step 3: Evaluate health
        issues = HealthChecker.evaluate(metrics)

        # Step 4: Open an incident for each new problem, or update the one
        # that is already active for the same type
        incidents = IncidentGenerator.generate_incidents(issues)
        created = 0

        for incident_data in incidents:
            _, is_new = report_incident(
                db,
                {**incident_data, "computer_id": computer_id},
                programs
            )
            created += is_new

        # Step 5: Resolve incidents whose metric is back to normal
        resolved = resolve_recovered_incidents(db, computer_id)

        return {
            "metrics": metrics,
            "issues": issues,
            "metrics_saved": True,
            "incidents_created": created,
            "incidents_updated": len(incidents) - created,
            "incidents_resolved": resolved
        }
