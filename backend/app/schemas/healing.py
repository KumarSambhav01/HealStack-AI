from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict

ActionType = Literal["clear_temp_files", "restart_monitor", "restart_service"]

ActionStatus = Literal["PENDING", "RUNNING", "SUCCEEDED", "FAILED"]


class HealingRequest(BaseModel):
    # Anything besides these two fields is refused, so a request can never
    # carry a path, a command or other arguments.
    model_config = ConfigDict(extra="forbid")

    incident_id: int
    action_type: ActionType


class HealingActionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    incident_id: int
    incident_title: str
    action_type: str
    status: str
    verification_status: str
    is_simulated: bool
    logs: str
    error_message: Optional[str]
    created_at: datetime
    started_at: Optional[datetime]
    completed_at: Optional[datetime]


class ScenarioResponse(BaseModel):
    message: str
