from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    text
)
from sqlalchemy.sql import func

from backend.app.core.database import Base


class Alert(Base):
    """
    One message for one channel. It is stored before it is sent, so that a
    lost internet connection only delays it.
    """

    __tablename__ = "alerts"

    __table_args__ = (
        CheckConstraint(
            "channel IN ('TELEGRAM', 'EMAIL')", name="ck_alerts_channel"
        ),
        CheckConstraint(
            "status IN ('PENDING', 'SENT', 'FAILED')", name="ck_alerts_status"
        ),
        CheckConstraint(
            "(incident_id IS NULL) <> (outage_id IS NULL)",
            name="ck_alerts_subject"
        ),
        Index(
            "ix_alerts_pending",
            "next_attempt_at",
            postgresql_where=text("status = 'PENDING'")
        ),
    )

    id = Column(Integer, primary_key=True)

    incident_id = Column(
        Integer,
        ForeignKey("incidents.id", ondelete="CASCADE"),
        nullable=True
    )

    outage_id = Column(
        Integer,
        ForeignKey(
            "outages.id", ondelete="CASCADE", name="fk_alerts_outage_id"
        ),
        nullable=True
    )

    # An email address or a Telegram chat. Empty for alerts to the owner,
    # which go where the settings in .env say.
    recipient = Column(String(254), nullable=True)

    channel = Column(String(20), nullable=False)

    subject = Column(String(255), nullable=False)

    body = Column(Text, nullable=False)

    status = Column(String(20), nullable=False, default="PENDING")

    attempts = Column(Integer, nullable=False, default=0)

    next_attempt_at = Column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    error = Column(Text, nullable=True)

    created_at = Column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    sent_at = Column(DateTime(timezone=True), nullable=True)
