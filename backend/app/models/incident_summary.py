from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.sql import func

from backend.app.core.database import Base


class IncidentSummary(Base):
    """
    A summary of one incident, written by a language model.
    """

    __tablename__ = "incident_summaries"

    incident_id = Column(
        Integer,
        ForeignKey("incidents.id", ondelete="CASCADE"),
        primary_key=True
    )

    text = Column(Text, nullable=False)

    model = Column(String(100), nullable=False)

    created_at = Column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
