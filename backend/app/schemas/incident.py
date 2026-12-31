from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

IncidentStatus = Literal["OPEN", "HEALING", "RESOLVED", "CLOSED"]


class IncidentBase(BaseModel):
    title: str
    description: Optional[str] = None
    severity: str


class IncidentCreate(IncidentBase):
    title: str = Field(min_length=1, max_length=255)
    severity: str = Field(min_length=1, max_length=50)


class IncidentUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = None
    severity: Optional[str] = Field(None, min_length=1, max_length=50)
    status: Optional[IncidentStatus] = None

    @field_validator("title", "severity", "status")
    @classmethod
    def not_null(cls, value):
        # These may be left out of the request, but not set to null.
        if value is None:
            raise ValueError("must not be null")
        return value


class IncidentResponse(IncidentBase):
    id: int
    incident_type: str
    status: str
    created_at: datetime
    updated_at: datetime
    resolved_at: Optional[datetime] = None

    class Config:
        from_attributes = True