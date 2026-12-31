from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

# HEALING is missing on purpose: only the healing engine sets it.
IncidentStatus = Literal["OPEN", "RESOLVED", "CLOSED"]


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


class RootCauseResponse(BaseModel):
    cause: str
    confidence: str
    evidence: List[str]

    model_config = ConfigDict(from_attributes=True)


class SummaryResponse(BaseModel):
    text: str
    model: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True, protected_namespaces=())


class TimelineEvent(BaseModel):
    time: datetime
    kind: str
    text: str


class IncidentResponse(IncidentBase):
    id: int
    computer_id: int
    computer_name: str
    incident_type: str
    target: Optional[str] = None
    status: str
    created_at: datetime
    updated_at: datetime
    resolved_at: Optional[datetime] = None

    # Empty for incidents from before step 4 and those created by hand.
    root_cause: Optional[RootCauseResponse] = None

    # True when HealStack was off for part of the time, so the real duration
    # is unknown. Only filled in by the incident list.
    includes_downtime: bool = False

    # The action that may heal this incident, if there is one
    healing_action: Optional[str] = None

    summary: Optional[SummaryResponse] = None

    model_config = ConfigDict(from_attributes=True)