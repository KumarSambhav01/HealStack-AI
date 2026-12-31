from alembic import context

from backend.app.core.database import Base, engine

# Import every model so Alembic can compare them with the database.
from backend.app.models.alert import Alert  # noqa: F401
from backend.app.models.anomaly import Anomaly  # noqa: F401
from backend.app.models.app_setting import AppSetting  # noqa: F401
from backend.app.models.computer import Computer  # noqa: F401
from backend.app.models.endpoint import (  # noqa: F401
    Endpoint,
    EndpointCheck,
    Outage
)
from backend.app.models.healing_action import HealingAction  # noqa: F401
from backend.app.models.incident import Incident  # noqa: F401
from backend.app.models.incident_summary import IncidentSummary  # noqa: F401
from backend.app.models.monitoring_metric import MonitoringMetric  # noqa: F401
from backend.app.models.root_cause import RootCause  # noqa: F401
from backend.app.models.user import (  # noqa: F401
    EmailToken,
    User,
    UserSession
)


if context.is_offline_mode():
    raise SystemExit("Offline migrations are not supported.")

with engine.connect() as connection:
    context.configure(
        connection=connection,
        target_metadata=Base.metadata
    )

    with context.begin_transaction():
        context.run_migrations()
