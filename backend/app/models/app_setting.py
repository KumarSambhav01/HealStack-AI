from sqlalchemy import Column, String

from backend.app.core.database import Base


class AppSetting(Base):
    """
    A setting that is changed in the app, so it survives a restart.
    """

    __tablename__ = "app_settings"

    key = Column(String(50), primary_key=True)

    value = Column(String(255), nullable=False)
