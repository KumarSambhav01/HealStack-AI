from fastapi import APIRouter

from backend.app.healing import containers
from backend.app.schemas.container import ContainerListResponse

router = APIRouter(
    prefix="/api/v1/containers",
    tags=["Containers"]
)


@router.get("/", response_model=ContainerListResponse)
def get_containers():
    try:
        managed, others = containers.list_managed_and_count_others()
    except containers.DockerUnavailable:
        return {"docker_available": False, "managed": [], "other_count": 0}

    return {
        "docker_available": True,
        "managed": managed,
        "other_count": others
    }
