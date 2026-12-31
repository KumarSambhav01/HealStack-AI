from backend.app.core.config import settings


class HealthChecker:
    """
    Evaluates system metrics and determines health status.
    """

    CPU_THRESHOLD = settings.CPU_THRESHOLD
    MEMORY_THRESHOLD = settings.MEMORY_THRESHOLD
    DISK_THRESHOLD = settings.DISK_THRESHOLD

    @classmethod
    def thresholds(cls):
        return {
            "cpu_usage": cls.CPU_THRESHOLD,
            "memory_usage": cls.MEMORY_THRESHOLD,
            "disk_usage": cls.DISK_THRESHOLD
        }

    @classmethod
    def evaluate(cls, metrics: dict):
        issues = []

        if metrics["cpu_usage"] > cls.CPU_THRESHOLD:
            issues.append(
                {
                    "type": "CPU",
                    "value": metrics["cpu_usage"],
                    "severity": "HIGH",
                    "message": "CPU usage exceeded threshold"
                }
            )

        if metrics["memory_usage"] > cls.MEMORY_THRESHOLD:
            issues.append(
                {
                    "type": "MEMORY",
                    "value": metrics["memory_usage"],
                    "severity": "HIGH",
                    "message": "Memory usage exceeded threshold"
                }
            )

        if metrics["disk_usage"] > cls.DISK_THRESHOLD:
            issues.append(
                {
                    "type": "DISK",
                    "value": metrics["disk_usage"],
                    "severity": "HIGH",
                    "message": "Disk usage exceeded threshold"
                }
            )

        return issues