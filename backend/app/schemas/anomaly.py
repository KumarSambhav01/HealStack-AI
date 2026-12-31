from pydantic import BaseModel, ConfigDict
from datetime import datetime


class AnomalyResponse(BaseModel):
    id: int
    metric_id: int
    metric_type: str
    metric_value: float
    typical_value: float
    anomaly_score: float
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)