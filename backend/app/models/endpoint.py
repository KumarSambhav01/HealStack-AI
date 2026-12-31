from sqlalchemy import (
    BigInteger,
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


class Endpoint(Base):
    """Someone's backend: an address that is checked every minute."""

    __tablename__ = "endpoints"

    __table_args__ = (
        CheckConstraint(
            "state IN ('WAITING', 'UP', 'DOWN')", name="ck_endpoints_state"
        ),
    )

    id = Column(Integer, primary_key=True)

    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    name = Column(String(60), nullable=False)

    url = Column(String(500), nullable=False)

    is_paused = Column(Boolean, nullable=False, default=False)

    # WAITING until the first check
    state = Column(String(10), nullable=False, default="WAITING")

    # Failed checks in a row
    failures = Column(Integer, nullable=False, default=0)

    next_check_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        index=True
    )

    created_at = Column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    user = relationship("User")


class EndpointCheck(Base):

    __tablename__ = "endpoint_checks"

    __table_args__ = (
        Index(
            "ix_endpoint_checks_endpoint_time", "endpoint_id", "checked_at"
        ),
    )

    id = Column(BigInteger, primary_key=True)

    endpoint_id = Column(
        Integer,
        ForeignKey("endpoints.id", ondelete="CASCADE"),
        nullable=False
    )

    checked_at = Column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    # Empty when the check went well. See ai_engine/outage_cause.py
    problem = Column(String(20), nullable=True)

    status_code = Column(Integer, nullable=True)

    response_ms = Column(Integer, nullable=True)


class Outage(Base):

    __tablename__ = "outages"

    __table_args__ = (
        Index("ix_outages_endpoint_time", "endpoint_id", "started_at"),
        Index(
            "uq_outages_one_open",
            "endpoint_id",
            unique=True,
            postgresql_where=text("ended_at IS NULL")
        ),
    )

    id = Column(Integer, primary_key=True)

    endpoint_id = Column(
        Integer,
        ForeignKey("endpoints.id", ondelete="CASCADE"),
        nullable=False
    )

    started_at = Column(DateTime(timezone=True), nullable=False)

    ended_at = Column(DateTime(timezone=True), nullable=True)

    problem = Column(String(20), nullable=False)

    status_code = Column(Integer, nullable=True)

    # What was different just before, if anything
    evidence = Column(Text, nullable=True)
