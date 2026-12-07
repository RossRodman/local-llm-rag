"""What the benchmark ran on: the computer, its processor, memory and GPU."""

import os
import platform
import re
import subprocess
from pathlib import Path


def _run(*command: str) -> str:
    try:
        return subprocess.run(
            command, capture_output=True, text=True, timeout=10, check=True
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def _gb(n_bytes: int) -> str:
    return f"{round(n_bytes / 1024**3)} GB"


def _mac() -> str:
    # Only these three fields: the overview also lists serial numbers.
    overview = _run("system_profiler", "SPHardwareDataType")
    fields = dict(re.findall(r"^\s*(Model Name|Chip|Memory): (.+)$", overview, re.MULTILINE))
    if fields:
        chip = fields.get("Chip") or platform.processor()
        return f"{fields.get('Model Name', 'Mac')}, {chip}, {fields.get('Memory', '?')}"
    memory = _run("sysctl", "-n", "hw.memsize").strip()
    chip = _run("sysctl", "-n", "machdep.cpu.brand_string").strip() or platform.machine()
    return f"Mac, {chip}, {_gb(int(memory))}" if memory.isdigit() else f"Mac, {chip}"


def _linux() -> str:
    cpu = platform.machine()
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.exists():
        found = re.search(r"^model name\s*:\s*(.+)$", cpuinfo.read_text(), re.MULTILINE)
        cpu = found.group(1).strip() if found else cpu
    parts = [f"{cpu} ({os.cpu_count()} threads)"]
    meminfo = Path("/proc/meminfo")
    if meminfo.exists():
        found = re.search(r"^MemTotal:\s*(\d+) kB", meminfo.read_text(), re.MULTILINE)
        if found:
            parts.append(_gb(int(found.group(1)) * 1024))
    gpus = _run("nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader")
    parts += [f"{gpu.strip()}" for gpu in gpus.splitlines() if gpu.strip()]
    return ", ".join(parts)


def describe() -> str:
    """For example "MacBook Air, Apple M3, 16 GB", or a Linux CPU with its GPUs."""
    system = platform.system()
    if system == "Darwin":
        return _mac()
    if system == "Linux":
        return _linux()
    return f"{system} {platform.machine()}, {os.cpu_count()} threads"
