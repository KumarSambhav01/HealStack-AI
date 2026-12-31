from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    false,
    true
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from backend.app.core.database import Base


class User(Base):

    __tablename__ = "users"

    id = Column(Integer, primary_key=True)

    # Always lower case. For everyone who signed up it is their confirmed
    # email address; owners are created with a script and may use any name.
    username = Column(String(254), nullable=False, unique=True)

    password_hash = Column(String(255), nullable=False)

    # Owners also see and control the computer HealStack runs on.
    is_admin = Column(
        Boolean, nullable=False, default=False, server_default=false()
    )

    is_blocked = Column(
        Boolean, nullable=False, default=False, server_default=false()
    )

    email_alerts = Column(
        Boolean, nullable=False, default=True, server_default=true()
    )

    telegram_chat_id = Column(String(32), nullable=True)

    # Set while the user is connecting Telegram
    telegram_code_hash = Column(String(64), nullable=True)

    telegram_code_expires_at = Column(DateTime(timezone=True), nullable=True)

    created_at = Column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class UserSession(Base):
    """
    One signed-in browser. Only a hash of the cookie is stored, so a copy of
    the database is not enough to take over a session.
    """

    __tablename__ = "user_sessions"

    token_hash = Column(String(64), primary_key=True)

    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False
    )

    expires_at = Column(DateTime(timezone=True), nullable=False)

    user = relationship("User")


class EmailToken(Base):
    """
    A link sent by email, to confirm an address or to reset a password. Only
    its hash is stored.
    """

    __tablename__ = "email_tokens"

    __table_args__ = (
        CheckConstraint(
            "purpose IN ('SIGN_UP', 'RESET')", name="ck_email_tokens_purpose"
        ),
    )

    token_hash = Column(String(64), primary_key=True)

    email = Column(String(254), nullable=False, index=True)

    purpose = Column(String(20), nullable=False)

    # The password chosen at sign-up. It belongs to this link, so nobody can
    # slip their own password into an address someone else is confirming.
    password_hash = Column(String(255), nullable=True)

    created_at = Column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    expires_at = Column(DateTime(timezone=True), nullable=False)
