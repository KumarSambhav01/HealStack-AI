from sqlalchemy import (
    JSON,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from backend.app.core.database import Base


class RootCause(Base):
    """
    The most likely cause of one incident, with the evidence for it.
    """

    __tablename__ = "root_causes"

    __table_args__ = (
        CheckConstraint(
            "confidence IN ('HIGH', 'MEDIUM', 'LOW')",
            name="ck_root_causes_confidence"
        ),
    )

    # One cause per incident, so the incident is the key.
    incident_id = Column(
        Integer,
        ForeignKey("incidents.id", ondelete="CASCADE"),
        primary_key=True
    )

    cause = Column(Text, nullable=False)

    confidence = Column(String(10), nullable=False)

    evidence = Column(JSON, nullable=False)

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now()
    )

    incident = relationship("Incident", back_populates="root_cause")
