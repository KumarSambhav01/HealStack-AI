from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.security import require_agent
from backend.app.models.computer import Computer
from backend.app.monitoring.monitoring_service import MonitoringService
from backend.app.monitoring.process_snapshot import ProgramUsage
from backend.app.schemas.monitoring_metric import MonitoringMetricResponse
from backend.app.services.computer_service import (
    ComputerError,
    add_computer,
    list_computers,
    mark_seen,
    remove_computer
)

router = APIRouter(
    prefix="/api/v1/computers",
    tags=["Computers"]
)

# Agents sign in with their own token, not as a user.
agent_router = APIRouter(
    prefix="/api/v1/agent",
    tags=["Agent"]
)


class ComputerResponse(BaseModel):
    id: int
    name: str
    is_local: bool
    is_online: bool
    last_seen_at: Optional[datetime]
    latest_metric: Optional[MonitoringMetricResponse]


class NewComputer(BaseModel):
    name: str = Field(min_length=1, max_length=50)


class NewComputerResponse(BaseModel):
    id: int
    name: str
    # Shown only this once: HealStack stores just a hash of it.
    token: str


class Program(BaseModel):
    name: str = Field(max_length=100)
    percent: float = Field(ge=0, le=100, allow_inf_nan=False)
    processes: int = Field(ge=1)


class AgentReading(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cpu_usage: float = Field(ge=0, le=100, allow_inf_nan=False)
    memory_usage: float = Field(ge=0, le=100, allow_inf_nan=False)
    disk_usage: float = Field(ge=0, le=100, allow_inf_nan=False)
    programs_by_cpu: List[Program] = Field(default=[], max_length=10)
    programs_by_memory: List[Program] = Field(default=[], max_length=10)


@router.get("/", response_model=List[ComputerResponse])
def get_computers(db: Session = Depends(get_db)):
    return list_computers(db)


@router.post("/", response_model=NewComputerResponse, status_code=201)
def create_computer(new: NewComputer, db: Session = Depends(get_db)):
    try:
        computer, token = add_computer(db, new.name)
    except ComputerError as e:
        raise HTTPException(status_code=409, detail=str(e))

    return {"id": computer.id, "name": computer.name, "token": token}


@router.delete("/{computer_id}", status_code=204)
def delete_computer(computer_id: int, db: Session = Depends(get_db)):
    try:
        if not remove_computer(db, computer_id):
            raise HTTPException(status_code=404, detail="Computer not found")
    except ComputerError as e:
        raise HTTPException(status_code=409, detail=str(e))


@agent_router.post("/readings", status_code=204)
def receive_reading(
    reading: AgentReading,
    computer: Computer = Depends(require_agent),
    db: Session = Depends(get_db)
):
    computer_id = computer.id
    mark_seen(db, computer)

    MonitoringService.process_reading(
        db,
        reading.model_dump(
            include={"cpu_usage", "memory_usage", "disk_usage"}
        ),
        computer_id=computer_id,
        programs={
            "cpu": _programs(reading.programs_by_cpu),
            "memory": _programs(reading.programs_by_memory)
        }
    )


def _programs(programs: List[Program]) -> List[ProgramUsage]:
    return sorted(
        (ProgramUsage(p.name, p.percent, p.processes) for p in programs),
        key=lambda program: program.percent,
        reverse=True
    )
