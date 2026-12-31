from pydantic import BaseModel, ConfigDict
from datetime import datetime


class MonitoringMetricResponse(BaseModel):
    id: int
    cpu_usage: float
    memory_usage: float
    disk_usage: float
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)