from sqlalchemy import (
    Boolean,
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
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from backend.app.core.database import Base

UNFINISHED = text("status IN ('PENDING', 'RUNNING')")


class HealingAction(Base):
    """
    One healing attempt, successful or not.

    status says whether the action ran. verification_status says whether the
    problem went away.
    """

    __tablename__ = "healing_actions"

    __table_args__ = (
        CheckConstraint(
            "action_type IN ('clear_temp_files', 'restart_monitor', "
            "'restart_service', 'restart_container')",
            name="ck_healing_actions_action_type"
        ),
        CheckConstraint(
            "triggered_by IN ('MANUAL', 'AUTOMATIC')",
            name="ck_healing_actions_triggered_by"
        ),
        CheckConstraint(
            "status IN ('PENDING', 'RUNNING', 'SUCCEEDED', 'FAILED')",
            name="ck_healing_actions_status"
        ),
        CheckConstraint(
            "verification_status IN "
            "('PENDING', 'RECOVERED', 'NOT_RECOVERED', 'SKIPPED')",
            name="ck_healing_actions_verification_status"
        ),
        # PostgreSQL itself refuses a second unfinished attempt for the same
        # incident, or the same action running twice at once.
        Index(
            "uq_healing_actions_unfinished_incident",
            "incident_id",
            unique=True,
            postgresql_where=UNFINISHED
        ),
        Index(
            "uq_healing_actions_unfinished_action",
            "action_type",
            unique=True,
            postgresql_where=UNFINISHED
        ),
    )

    id = Column(Integer, primary_key=True)

    incident_id = Column(
        Integer,
        ForeignKey("incidents.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )

    action_type = Column(String(50), nullable=False)

    triggered_by = Column(
        String(20),
        nullable=False,
        default="MANUAL",
        server_default="MANUAL"
    )

    status = Column(String(20), nullable=False, default="PENDING")

    verification_status = Column(
        String(20),
        nullable=False,
        default="PENDING"
    )

    is_simulated = Column(Boolean, nullable=False)

    logs = Column(Text, nullable=False, default="")

    error_message = Column(Text, nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now()
    )

    started_at = Column(DateTime(timezone=True), nullable=True)

    completed_at = Column(DateTime(timezone=True), nullable=True)

    incident = relationship("Incident", back_populates="healing_actions")

    @property
    def incident_title(self):
        return self.incident.title

    @property
    def detected_at(self):
        return self.incident.created_at
