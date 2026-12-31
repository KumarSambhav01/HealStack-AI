from typing import List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.security import require_healing_key

from backend.app.schemas.healing import (
    ActionStatus,
    HealingActionResponse,
    HealingRequest,
    ScenarioResponse
)

from backend.app.services.healing_service import (
    HealingError,
    execute_healing_action,
    get_healing_history
)

from backend.app.services.scenario_service import SCENARIOS

router = APIRouter(
    prefix="/api/v1/healing",
    tags=["Healing"]
)


@router.post(
    "/run",
    response_model=HealingActionResponse,
    status_code=201,
    dependencies=[Depends(require_healing_key)]
)
def run_healing(
    request: HealingRequest,
    db: Session = Depends(get_db)
):
    try:
        return execute_healing_action(
            db,
            request.incident_id,
            request.action_type
        )
    except HealingError as e:
        raise HTTPException(status_code=e.status_code, detail=e.message)


@router.get(
    "/history",
    response_model=List[HealingActionResponse]
)
def healing_history(
    incident_id: Optional[int] = None,
    status: Optional[ActionStatus] = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db)
):
    return get_healing_history(db, incident_id, status, limit, offset)


@router.post(
    "/scenarios/{name}",
    response_model=ScenarioResponse,
    dependencies=[Depends(require_healing_key)]
)
def start_scenario(
    name: Literal["temp-files", "monitoring", "service"],
    db: Session = Depends(get_db)
):
    """Cause a controlled problem, to try out healing."""
    return {"message": SCENARIOS[name](db)}
