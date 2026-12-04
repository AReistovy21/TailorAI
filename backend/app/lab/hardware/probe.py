"""Reads the machine's components; the service depends on the protocol, not on this."""

import ctypes
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Protocol

from app.core.settings import BACKEND_DIR
from app.lab.hardware.domain import Gpu, GpuSample, Hardware

NVIDIA_SMI_TIMEOUT_SECONDS: int = 10
GPU_QUERY: list[str] = [
    "--query-gpu=name,memory.total,memory.free",
    "--format=csv,noheader,nounits",
]
TELEMETRY_QUERY: list[str] = [
    "--query-gpu=memory.used,utilization.gpu,temperature.gpu,power.draw",
    "--format=csv,noheader,nounits",
]


class HardwareProbe(Protocol):
    def read(self) -> Hardware: ...


class TelemetryReader(Protocol):
    def read(self) -> list[GpuSample]: ...


def run_nvidia_smi(args: list[str]) -> str | None:
    """Stdout of `nvidia-smi <args>`, or None when the tool is missing or fails."""
    try:
        result = subprocess.run(
            ["nvidia-smi", *args],
            capture_output=True,
            text=True,
            timeout=NVIDIA_SMI_TIMEOUT_SECONDS,
            check=True,
        )
    except (FileNotFoundError, subprocess.SubprocessError):
        return None  # no NVIDIA driver: the machine is CPU-only for us
    return result.stdout


def parse_nvidia_smi(output: str) -> list[Gpu]:
    """One GPU per CSV line `name, total MiB, free MiB`; a malformed line is skipped."""
    gpus: list[Gpu] = []
    for line in output.splitlines():
        parts = [part.strip() for part in line.rsplit(",", 2)]
        if len(parts) != 3 or not (parts[1].isdigit() and parts[2].isdigit()):
            continue
        gpus.append(
            Gpu(name=parts[0], vram_total_mb=int(parts[1]), vram_free_mb=int(parts[2]))
        )
    return gpus


def _number(text: str) -> float | None:
    try:
        return float(text)
    except ValueError:
        return None


def parse_telemetry(output: str) -> list[GpuSample]:
    """One sample per CSV line `memory MiB, util %, temp C, power W`.

    `[N/A]` power gives None; any other malformed line is skipped.
    """
    samples: list[GpuSample] = []
    for line in output.splitlines():
        parts = [part.strip() for part in line.split(",")]
        if len(parts) != 4:
            continue
        memory, utilization, temperature = (_number(p) for p in parts[:3])
        if memory is None or utilization is None or temperature is None:
            continue
        power = _number(parts[3])
        if power is None and parts[3] != "[N/A]":
            continue
        # some drivers print the temperature with decimals
        samples.append(
            GpuSample(
                memory_used_mb=round(memory),
                utilization_pct=round(utilization),
                temperature_c=round(temperature),
                power_w=power,
            )
        )
    return samples


class NvidiaSmiTelemetry:
    """Real telemetry reader; [] when there is no NVIDIA GPU or driver."""

    def read(self) -> list[GpuSample]:
        output = run_nvidia_smi(TELEMETRY_QUERY)
        return [] if output is None else parse_telemetry(output)


class _MemoryStatus(ctypes.Structure):
    _fields_ = [
        ("length", ctypes.c_ulong),
        ("memory_load", ctypes.c_ulong),
        ("total_phys", ctypes.c_ulonglong),
        ("avail_phys", ctypes.c_ulonglong),
        ("total_page_file", ctypes.c_ulonglong),
        ("avail_page_file", ctypes.c_ulonglong),
        ("total_virtual", ctypes.c_ulonglong),
        ("avail_virtual", ctypes.c_ulonglong),
        ("avail_extended", ctypes.c_ulonglong),
    ]


def _ram_total_bytes() -> int:
    if sys.platform == "win32":
        status = _MemoryStatus()
        status.length = ctypes.sizeof(_MemoryStatus)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
        return int(status.total_phys)
    return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")


def ram_available_bytes() -> int:
    """RAM the OS can hand out now (free plus reclaimable cache)."""
    if sys.platform == "win32":
        status = _MemoryStatus()
        status.length = ctypes.sizeof(_MemoryStatus)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
        return int(status.avail_phys)
    meminfo = Path("/proc/meminfo")
    if meminfo.exists():
        for line in meminfo.read_text(encoding="ascii").splitlines():
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) * 1024
    # shortcut: free pages only (no cache) outside Linux and Windows
    return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_AVPHYS_PAGES")


class SystemProbe:
    """Real probe: `nvidia-smi` for GPUs, the OS for the rest."""

    def __init__(self, disk_path: Path = BACKEND_DIR) -> None:
        # shortcut: reports the drive of the backend; point it at the models
        # directory once P1 part 3 configures one.
        self._disk_path = disk_path

    def read(self) -> Hardware:
        return Hardware(
            os=platform.system(),
            os_version=platform.release(),
            cpu_count=os.cpu_count() or 1,
            ram_total_bytes=_ram_total_bytes(),
            disk_free_bytes=shutil.disk_usage(self._disk_path).free,
            gpus=self._gpus(),
        )

    def _gpus(self) -> list[Gpu]:
        output = run_nvidia_smi(GPU_QUERY)
        return [] if output is None else parse_nvidia_smi(output)
