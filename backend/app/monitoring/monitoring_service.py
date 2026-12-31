from sqlalchemy.orm import Session

from backend.app.monitoring.metrics_collector import MetricsCollector
from backend.app.monitoring.health_checker import HealthChecker
from backend.app.monitoring.incident_generator import IncidentGenerator
from backend.app.monitoring.temp_folder_check import check_temp_folder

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

        # Step 1: Collect metrics
        metrics = MetricsCollector.collect_metrics()

        # Step 2: Store metrics in database
        create_monitoring_metric(
            db=db,
            metrics=metrics
        )

        # Step 3: Evaluate health
        issues = HealthChecker.evaluate(metrics)

        # Step 4: Generate incident payloads
        incidents = IncidentGenerator.generate_incidents(
            issues
        )

        # Step 5: Open an incident for each new problem, or update the one
        # that is already active for the same type
        created = 0

        for incident_data in incidents:
            _, is_new = report_incident(db, incident_data)
            created += is_new

        # Step 6: Resolve incidents whose metric is back to normal
        resolved = resolve_recovered_incidents(db)

        # Step 7: Check HealStack's own temporary folder
        temp_created, temp_resolved = check_temp_folder(db)

        return {
            "metrics": metrics,
            "issues": issues,
            "metrics_saved": True,
            "incidents_created": created + temp_created,
            "incidents_updated": len(incidents) - created,
            "incidents_resolved": resolved + temp_resolved
        }
