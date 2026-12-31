"""
Which programs use the CPU and memory right now.

Only program names are recorded, never command lines or window titles.
"""
import os
import time
from collections import defaultdict
from dataclasses import dataclass
from typing import Dict, List

import psutil

# Process ids of the CPU test, so that it is recognised as a test.
cpu_test_pids = set()

FRIENDLY_NAMES = {
    "vmmem": "Docker and WSL (vmmem)",
    "vmmemwsl": "Docker and WSL (vmmemWSL)",
    "msmpeng": "Windows Defender (MsMpEng)",
    "memcompression": "Windows memory compression"
}

CPU_TEST = "the HealStack CPU test"


@dataclass(frozen=True)
class ProgramUsage:
    name: str
    percent: float  # of the whole computer
    processes: int


def _program_name(process) -> str:
    if process.pid in cpu_test_pids:
        return CPU_TEST

    if process.pid == os.getpid():
        return "HealStack itself"

    name = process.info["name"] or "unknown"

    if name.lower().endswith(".exe"):
        name = name[:-4]

    return FRIENDLY_NAMES.get(name.lower().replace(" ", ""), name)


def _processes():
    # Process 0 on Windows is the idle time of the CPU, not a program.
    return [
        process for process in psutil.process_iter(["name"])
        if process.pid != 0
    ]


def _ranked(usage: Dict[str, List[float]]) -> List[ProgramUsage]:
    """One entry per program: a browser alone can have 30 processes."""
    programs = [
        ProgramUsage(name, sum(values), len(values))
        for name, values in usage.items()
    ]
    return sorted(programs, key=lambda p: p.percent, reverse=True)


def programs_by_cpu(seconds: float = 1) -> List[ProgramUsage]:
    processes = _processes()

    for process in processes:
        try:
            process.cpu_percent(None)
        except psutil.Error:
            pass

    time.sleep(seconds)

    usage = defaultdict(list)

    for process in processes:
        try:
            # psutil counts one full core as 100%.
            share = process.cpu_percent(None) / psutil.cpu_count()
            usage[_program_name(process)].append(share)
        except psutil.Error:
            pass  # it ended, or Windows does not allow reading it

    return _ranked(usage)


def programs_by_memory() -> List[ProgramUsage]:
    usage = defaultdict(list)
    total = psutil.virtual_memory().total

    for process in _processes():
        try:
            share = process.memory_info().rss / total * 100
            usage[_program_name(process)].append(share)
        except psutil.Error:
            pass

    return _ranked(usage)
