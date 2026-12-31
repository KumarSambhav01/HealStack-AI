from typing import List, Optional

from pydantic import BaseModel, ConfigDict


class ContainerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    image: str
    state: str
    health: Optional[str]
    problem: Optional[str]
    is_working: bool
    since: str


class ContainerListResponse(BaseModel):
    docker_available: bool
    managed: List[ContainerResponse]
    other_count: int
