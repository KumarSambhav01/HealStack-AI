"""
Everything HealStack does with Docker.

Only containers labelled healstack.managed=true are ever inspected closely or
restarted. All others on the computer are counted, never touched.
"""
from contextlib import contextmanager
from dataclasses import dataclass
from typing import List, Optional, Tuple

import docker
from docker.errors import DockerException

LABEL = "healstack.managed"

DEMO_CONTAINER = "healstack_demo"


class DockerUnavailable(Exception):
    """Docker is not running or can't be reached."""


class ContainerNotManaged(Exception):
    """The container does not exist or does not have the label."""


@dataclass(frozen=True)
class ContainerInfo:
    name: str
    image: str
    state: str
    health: Optional[str]
    exit_code: int
    since: str
    out_of_memory: bool = False
    health_output: str = ""

    @property
    def problem(self) -> Optional[str]:
        """Why the container is down, or None."""
        if self.state in ("exited", "dead"):
            return f"stopped with exit code {self.exit_code}"
        if self.state == "created":
            return "was created but never started"
        if self.state == "running" and self.health == "unhealthy":
            return "is running but fails its health check"
        return None

    @property
    def is_working(self) -> bool:
        """False while starting: that is neither down nor working yet."""
        return self.state == "running" and self.health in (None, "healthy")


@contextmanager
def _docker():
    client = None

    try:
        client = docker.from_env(timeout=20)
        yield client
    except (DockerException, OSError) as e:
        raise DockerUnavailable(f"Docker problem: {e}") from e
    finally:
        if client is not None:
            client.close()


def _managed(client):
    return client.containers.list(
        all=True,
        filters={"label": f"{LABEL}=true"},
        ignore_removed=True
    )


def _describe(container) -> ContainerInfo:
    state = container.attrs["State"]
    running = state["Status"] == "running"
    health = state.get("Health") or {}
    checks = health.get("Log") or [{}]

    return ContainerInfo(
        name=container.name,
        image=container.attrs["Config"]["Image"],
        state=state["Status"],
        health=health.get("Status"),
        exit_code=state.get("ExitCode", 0),
        since=state["StartedAt"] if running else state["FinishedAt"],
        out_of_memory=state.get("OOMKilled", False),
        health_output=(checks[-1].get("Output") or "").strip()[:200]
    )


def is_docker_available() -> bool:
    try:
        with _docker():
            return True
    except DockerUnavailable:
        return False


def list_managed() -> List[ContainerInfo]:
    with _docker() as client:
        return sorted(
            (_describe(container) for container in _managed(client)),
            key=lambda info: info.name
        )


def list_managed_and_count_others() -> Tuple[List[ContainerInfo], int]:
    managed = list_managed()

    with _docker() as client:
        total = len(client.containers.list(all=True, sparse=True))

    return managed, max(total - len(managed), 0)


def _find(client, name: str):
    """The label is checked again here, right before anything is done."""
    for container in _managed(client):
        if container.name == name:
            return container

    raise ContainerNotManaged(
        f"No container named {name} is managed by HealStack"
    )


def get(name: str) -> ContainerInfo:
    with _docker() as client:
        return _describe(_find(client, name))


def restart(name: str):
    with _docker() as client:
        _find(client, name).restart(timeout=10)


def crash_demo():
    """Kill the demo container, the way a crash would end it."""
    with _docker() as client:
        _find(client, DEMO_CONTAINER).kill()
