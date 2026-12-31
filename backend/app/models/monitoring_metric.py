from sqlalchemy import Column
from sqlalchemy import Integer
from sqlalchemy import Float
from sqlalchemy import DateTime
from sqlalchemy import ForeignKey
from sqlalchemy import Index

from backend.app.core.database import Base
from backend.app.core.clock import utc_now
from backend.app.models.computer import LOCAL_COMPUTER_ID


class MonitoringMetric(Base):

    __tablename__ = "monitoring_metrics"

    __table_args__ = (
        Index(
            "ix_monitoring_metrics_computer_time",
            "computer_id",
            "created_at"
        ),
    )

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    computer_id = Column(
        Integer,
        ForeignKey(
            "computers.id",
            name="fk_monitoring_metrics_computer_id",
            ondelete="CASCADE"
        ),
        nullable=False,
        default=LOCAL_COMPUTER_ID,
        server_default="1"
    )

    cpu_usage = Column(
        Float,
        nullable=False
    )

    memory_usage = Column(
        Float,
        nullable=False
    )

    disk_usage = Column(
        Float,
        nullable=False
    )

    created_at = Column(
        DateTime,
        default=utc_now
    )