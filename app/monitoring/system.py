"""Host metrics collected with psutil."""

import os
from dataclasses import dataclass, field

import psutil


@dataclass(frozen=True)
class ProcessInfo:
    pid: int
    name: str
    memory_percent: float


@dataclass(frozen=True)
class SystemSnapshot:
    cpu_percent: float
    memory_percent: float
    disk_percent: float
    process_count: int
    processes: list[ProcessInfo] = field(default_factory=list)


def _disk_path() -> str:
    return "C:\\" if os.name == "nt" else "/"


def collect_system_snapshot(process_limit: int = 5) -> SystemSnapshot:
    cpu = psutil.cpu_percent(interval=None)
    memory = psutil.virtual_memory().percent
    disk = psutil.disk_usage(_disk_path()).percent

    processes: list[ProcessInfo] = []
    for proc in psutil.process_iter(["pid", "name", "memory_percent"]):
        try:
            info = proc.info
            processes.append(
                ProcessInfo(
                    pid=int(info["pid"]),
                    name=str(info["name"] or "unknown"),
                    memory_percent=round(float(info["memory_percent"] or 0.0), 2),
                )
            )
        except (psutil.Error, TypeError, ValueError):
            continue

    processes.sort(key=lambda item: item.memory_percent, reverse=True)
    return SystemSnapshot(
        cpu_percent=round(float(cpu), 2),
        memory_percent=round(float(memory), 2),
        disk_percent=round(float(disk), 2),
        process_count=len(processes),
        processes=processes[:process_limit],
    )
