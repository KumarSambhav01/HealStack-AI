"""A stand-in for the parts of the Docker client that HealStack uses."""
from docker.errors import DockerException


class FakeContainer:

    def __init__(self, name, managed=True, health=None):
        self.name = name
        self.managed = managed
        self.restarts = 0
        self.works_after_restart = True
        self.attrs = {
            "Config": {"Image": "test:1"},
            "State": {
                "Status": "running",
                "ExitCode": 0,
                "OOMKilled": False,
                "StartedAt": "2026-01-01T00:00:00Z",
                "FinishedAt": "2026-01-01T00:00:00Z"
            }
        }
        if health:
            self.attrs["State"]["Health"] = {"Status": health}

    def set(self, status, exit_code=0):
        self.attrs["State"].update(Status=status, ExitCode=exit_code)

    def kill(self):
        self.set("exited", 137)

    def restart(self, timeout):
        self.restarts += 1
        if self.works_after_restart:
            self.set("running")
            if "Health" in self.attrs["State"]:
                self.attrs["State"]["Health"]["Status"] = "healthy"
        else:
            self.set("exited", 1)


class FakeDocker:

    def __init__(self):
        self.all = []
        self.is_running = True
        self.containers = self

    def connect(self, timeout):
        if not self.is_running:
            raise DockerException("not running")
        return self

    def close(self):
        pass

    def add(self, name, **options):
        container = FakeContainer(name, **options)
        self.all.append(container)
        return container

    def list(self, all, filters=None, **_):
        assert all is True
        if filters is None:
            return self.all
        assert filters == {"label": "healstack.managed=true"}
        return [c for c in self.all if c.managed]
