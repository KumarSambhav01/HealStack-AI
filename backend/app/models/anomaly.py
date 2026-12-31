from sqlalchemy import Column
from sqlalchemy import Integer
from sqlalchemy import String
from sqlalchemy import Float
from sqlalchemy import DateTime
from sqlalchemy import ForeignKey
from sqlalchemy import Index

from backend.app.core.database import Base
from backend.app.core.clock import utc_now


class Anomaly(Base):

    __tablename__ = "anomalies"

    __table_args__ = (
        Index("uq_anomalies_metric_id", "metric_id", unique=True),
    )

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    # The reading this is about. Empty for anomalies from before step 4.
    metric_id = Column(
        Integer,
        ForeignKey(
            "monitoring_metrics.id",
            name="fk_anomalies_metric_id",
            ondelete="CASCADE"
        ),
        nullable=True
    )

    metric_type = Column(
        String,
        nullable=False
    )

    metric_value = Column(
        Float,
        nullable=False
    )

    # What this metric usually is
    typical_value = Column(
        Float,
        nullable=True
    )

    anomaly_score = Column(
        Float,
        nullable=False
    )

    status = Column(
        String,
        default="OPEN"
    )

    created_at = Column(
        DateTime,
        default=utc_now
    )