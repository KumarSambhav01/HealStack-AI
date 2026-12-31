from sqlalchemy import Column, Integer, String, DateTime, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from backend.app.core.database import Base


class Incident(Base):
    __tablename__ = "incidents"

    id = Column(Integer, primary_key=True, index=True)

    # CPU, MEMORY, DISK, TEMP_FILES, MONITOR_STALLED, SERVICE_DOWN,
    # CONTAINER_DOWN, or MANUAL for incidents created through the API
    incident_type = Column(
        String(50),
        nullable=False,
        default="MANUAL",
        server_default="MANUAL",
        index=True
    )

    # What the incident is about when there can be several of one type:
    # the name of the container
    target = Column(String(255), nullable=True)

    title = Column(String(255), nullable=False)

    description = Column(Text, nullable=True)

    severity = Column(String(50), nullable=False)

    status = Column(
        String(50),
        nullable=False,
        default="OPEN"
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now()
    )

    resolved_at = Column(DateTime(timezone=True), nullable=True)

    # "all" leaves the history to the database, which refuses to delete an
    # incident that has any.
    healing_actions = relationship(
        "HealingAction",
        back_populates="incident",
        passive_deletes="all",
        order_by="HealingAction.id"
    )

    root_cause = relationship(
        "RootCause",
        back_populates="incident",
        uselist=False,
        cascade="all, delete-orphan",
        passive_deletes=True
    )
