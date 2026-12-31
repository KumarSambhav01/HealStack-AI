from sqlalchemy import Column, DateTime, Integer, String
from sqlalchemy.sql import func

from backend.app.core.database import Base

# The computer HealStack itself runs on. The migration creates it first.
LOCAL_COMPUTER_ID = 1


class Computer(Base):

    __tablename__ = "computers"

    id = Column(Integer, primary_key=True)

    name = Column(String(50), nullable=False, unique=True)

    # Empty for the local computer, which needs no agent
    token_hash = Column(String(64), nullable=True, unique=True)

    # When its agent last sent a reading
    last_seen_at = Column(DateTime(timezone=True), nullable=True)

    created_at = Column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
