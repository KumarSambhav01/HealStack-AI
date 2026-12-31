"""
Finds the most likely cause of an incident.

Every conclusion comes from a rule and is stored with the evidence behind it.
When the evidence is thin, the confidence says so. Nothing is guessed.
"""
from dataclasses import dataclass, field
from datetime import timedelta, timezone
from statistics import median
from typing import Callable, Dict, List, Optional

from sqlalchemy.orm import Session

from backend.app.core.clock import utc_now
from backend.app.healing import containers, temp_files
from backend.app.models.anomaly import Anomaly
from backend.app.models.computer import LOCAL_COMPUTER_ID
from backend.app.models.incident import Incident
from backend.app.models.monitoring_metric import MonitoringMetric
from backend.app.monitoring.process_snapshot import (
    ProgramUsage,
    programs_by_cpu,
    programs_by_memory
)

HIGH, MEDIUM, LOW = "HIGH", "MEDIUM", "LOW"

# How far back to look for things that may be connected.
LOOK_BACK = timedelta(minutes=10)

METRIC_NAMES = {
    "cpu_usage": "CPU",
    "memory_usage": "Memory",
    "disk_usage": "Disk"
}


@dataclass
class Finding:
    cause: str
    confidence: str
    evidence: List[str] = field(default_factory=list)


def analyze(
    db: Session,
    incident: Incident,
    programs: Optional[dict] = None
) -> Finding:
    """
    programs: the busiest programs by "cpu" and "memory". Needed for other
    computers; on the local one HealStack looks for itself.
    """
    rule = RULES.get(incident.incident_type)

    if rule is None:
        raise LookupError(f"No rule for {incident.incident_type}")

    finding = rule(db, incident, programs or {})
    finding.evidence += _connected_events(db, incident)

    return finding


# What the rules share


def _programs(
    incident: Incident,
    programs: dict,
    kind: str,
    look: Callable[[], List[ProgramUsage]]
) -> List[ProgramUsage]:
    if incident.computer_id == LOCAL_COMPUTER_ID:
        return look()
    return programs.get(kind, [])


def _percent(value: float) -> str:
    return f"{value:.0f}%"


def _change(db: Session, incident: Incident, metric: str) -> List[str]:
    """Compare the newest reading with the ones of the last hour."""
    since = utc_now() - timedelta(hours=1)
    values = [
        value for (value,) in
        db.query(getattr(MonitoringMetric, metric))
        .filter(
            MonitoringMetric.computer_id == incident.computer_id,
            MonitoringMetric.created_at >= since
        )
        .order_by(MonitoringMetric.id)
    ]

    if len(values) < 6:
        return []

    *earlier, previous, latest = values
    usual = median(earlier)
    name = METRIC_NAMES[metric]

    if latest - usual < 5:
        return [f"{name} has been this high for most of the last hour."]

    if latest - previous > (latest - usual) / 2:
        return [
            f"{name} jumped suddenly from {_percent(previous)} "
            f"to {_percent(latest)}."
        ]

    return [
        f"{name} climbed step by step from about {_percent(usual)} "
        f"to {_percent(latest)} within the last hour."
    ]


def _connected_events(db: Session, incident: Incident) -> List[str]:
    since = incident.created_at - LOOK_BACK

    others = (
        db.query(Incident)
        .filter(
            Incident.id != incident.id,
            Incident.computer_id == incident.computer_id,
            Incident.created_at.between(since, incident.created_at)
        )
        .order_by(Incident.id.desc())
        .limit(3)
    )
    evidence = [
        f"Shortly before, another incident opened: {other.title}."
        for other in others
    ]

    unusual = (
        db.query(Anomaly)
        .join(MonitoringMetric, MonitoringMetric.id == Anomaly.metric_id)
        .filter(
            MonitoringMetric.computer_id == incident.computer_id,
            Anomaly.created_at >= since.astimezone(
                timezone.utc
            ).replace(tzinfo=None)
        )
        .order_by(Anomaly.anomaly_score.desc())
        .first()
    )

    if unusual:
        evidence.append(
            "Anomaly detection found an unusual reading: "
            f"{METRIC_NAMES[unusual.metric_type]} at "
            f"{_percent(unusual.metric_value)}, where "
            f"{_percent(unusual.typical_value)} is typical."
        )

    return evidence


def _list_programs(programs: List[ProgramUsage]) -> List[str]:
    lines = []

    for program in programs[:3]:
        if program.percent < 1:
            break
        count = (
            f" in {program.processes} processes"
            if program.processes > 1 else ""
        )
        lines.append(
            f"{_capital(program.name)} used "
            f"{_percent(program.percent)}{count}."
        )

    return lines


# The rules, one per incident type


def _high_cpu(db: Session, incident: Incident, programs: dict) -> Finding:
    programs = _programs(incident, programs, "cpu", programs_by_cpu)
    total = sum(program.percent for program in programs)
    evidence = _change(db, incident, "cpu_usage")

    if total < 40:
        return Finding(
            "A short burst of work that was over before HealStack could see "
            "which program caused it",
            LOW,
            evidence + [
                f"One second later, all programs together used only "
                f"{_percent(total)} of the CPU."
            ]
        )

    top = programs[0]
    evidence = _list_programs(programs) + evidence

    if top.percent >= total / 2:
        return Finding(f"{_capital(top.name)} is using most of the CPU", HIGH,
                       evidence)

    if top.percent >= total / 4:
        return Finding(
            f"{_capital(top.name)} is the biggest of several busy programs",
            MEDIUM, evidence
        )

    return Finding("Many programs are busy at the same time", MEDIUM, evidence)


def _high_memory(db: Session, incident: Incident, programs: dict) -> Finding:
    programs = _programs(incident, programs, "memory", programs_by_memory)
    evidence = _list_programs(programs) + _change(db, incident, "memory_usage")

    if not programs:
        return Finding("The cause could not be determined", LOW, evidence)

    top = programs[0]

    if top.percent >= 30:
        return Finding(
            f"{_capital(top.name)} is holding a large part of the memory",
            HIGH, evidence
        )

    return Finding(
        "Many open programs together fill the memory. "
        f"{_capital(top.name)} uses the most",
        MEDIUM, evidence
    )


def _full_disk(db: Session, incident: Incident, programs: dict) -> Finding:
    evidence = _change(db, incident, "disk_usage")
    is_local = incident.computer_id == LOCAL_COMPUTER_ID
    size = temp_files.folder_size_mb() if is_local else 0

    if size >= 1:
        evidence.append(
            f"HealStack's own temporary folder holds {size:.0f} MB."
        )

    if any("jumped" in line for line in evidence):
        return Finding(
            "Something wrote a lot of data in a short time", MEDIUM, evidence
        )

    return Finding(
        "The disk has filled up over time. HealStack does not search your "
        "files, so it can't say which ones are large",
        LOW, evidence
    )


def _temp_files(db: Session, incident: Incident, programs: dict) -> Finding:
    count, tests = temp_files.count_files()
    evidence = [
        f"The folder holds {count} files with "
        f"{temp_files.folder_size_mb():.0f} MB in total."
    ]

    if count and tests >= count / 2:
        return Finding(
            "The test \"Fill the temporary folder\" was started", HIGH,
            evidence + [f"{tests} of the files were written by the test."]
        )

    return Finding(
        "Temporary files were not cleaned up after use", MEDIUM, evidence
    )


def _monitoring_stopped(
    db: Session,
    incident: Incident,
    programs: dict
) -> Finding:
    # Imported here, because the scheduler itself reports incidents.
    from backend.app.monitoring.scheduler import MonitoringScheduler

    if not MonitoringScheduler.is_running():
        return Finding(
            "The monitoring loop was stopped", HIGH,
            ["The loop is not running, but the rest of the backend is."]
        )

    if MonitoringScheduler.last_error:
        return Finding(
            "Each monitoring cycle fails with an error", HIGH,
            [f"The last error was: {MonitoringScheduler.last_error[:300]}"]
        )

    return Finding(
        "A monitoring cycle is stuck and never finishes", MEDIUM,
        ["The loop is running and reported no error, but saves nothing."]
    )


EXIT_CODES = {
    0: ("It finished or was stopped normally", MEDIUM),
    125: ("Docker could not start it", HIGH),
    126: ("Its start command is not allowed to run", HIGH),
    127: ("Its start command does not exist in the image", HIGH),
    134: ("The program inside stopped itself after a serious error", MEDIUM),
    137: ("It was killed from outside, like a sudden crash", HIGH),
    139: ("The program inside crashed on invalid memory access", HIGH),
    143: ("Someone or something asked it to stop", HIGH)
}


def _container_down(
    db: Session,
    incident: Incident,
    programs: dict
) -> Finding:
    info = containers.get(incident.target)
    evidence = []

    day_ago = incident.created_at - timedelta(days=1)
    earlier = (
        db.query(Incident)
        .filter(
            Incident.id != incident.id,
            Incident.incident_type == incident.incident_type,
            Incident.target == incident.target,
            Incident.created_at >= day_ago
        )
        .count()
    )

    if earlier:
        times = "once" if earlier == 1 else f"{earlier} times"
        evidence.append(f"It already went down {times} in the last 24 hours.")

    if info.state == "running":
        if info.health_output:
            evidence.insert(0, f"The check answered: {info.health_output}")
        return Finding(
            "The program inside is running but no longer answers its "
            "health check", MEDIUM, evidence
        )

    if info.out_of_memory:
        return Finding(
            "It needed more memory than Docker allowed", HIGH,
            ["Docker reports that it was stopped for lack of memory."]
            + evidence
        )

    if info.state == "created":
        return Finding("It was created but never started", HIGH, evidence)

    cause, confidence = EXIT_CODES.get(
        info.exit_code,
        ("The program inside ended with an error", MEDIUM)
    )
    evidence.insert(0, f"Its exit code is {info.exit_code}.")

    if info.exit_code == 137:
        evidence.insert(1, "Docker reports that it was not out of memory.")

    return Finding(cause, confidence, evidence)


def _computer_offline(
    db: Session,
    incident: Incident,
    programs: dict
) -> Finding:
    return Finding(
        "It is switched off, asleep or without internet, or its agent has "
        "stopped",
        LOW,
        ["HealStack can't look inside a computer that does not answer."]
    )


def _test_service(db: Session, incident: Incident, programs: dict) -> Finding:
    return Finding("It was created as a test", HIGH)


def _capital(name: str) -> str:
    return name[0].upper() + name[1:]


RULES: Dict[str, Callable[[Session, Incident, dict], Finding]] = {
    "CPU": _high_cpu,
    "MEMORY": _high_memory,
    "DISK": _full_disk,
    "TEMP_FILES": _temp_files,
    "MONITOR_STALLED": _monitoring_stopped,
    "CONTAINER_DOWN": _container_down,
    "COMPUTER_OFFLINE": _computer_offline,
    "SERVICE_DOWN": _test_service
}
