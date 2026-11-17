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
from app.lab.hardware.schemas import GpuRead, HardwareRead

NVIDIA_SMI_TIMEOUT_SECONDS: int = 10
GPU_QUERY: list[str] = [
    "--query-gpu=name,memory.total,memory.free",
    "--format=csv,noheader,nounits",
]


class HardwareProbe(Protocol):
    def read(self) -> HardwareRead: ...


def parse_nvidia_smi(output: str) -> list[GpuRead]:
    """One GPU per CSV line `name, total MiB, free MiB`; a malformed line is skipped."""
    gpus: list[GpuRead] = []
    for line in output.splitlines():
        parts = [part.strip() for part in line.rsplit(",", 2)]
        if len(parts) != 3 or not (parts[1].isdigit() and parts[2].isdigit()):
            continue
        gpus.append(
            GpuRead(
                name=parts[0], vram_total_mb=int(parts[1]), vram_free_mb=int(parts[2])
            )
        )
    return gpus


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


class SystemProbe:
    """Real probe: `nvidia-smi` for GPUs, the OS for the rest."""

    def __init__(self, disk_path: Path = BACKEND_DIR) -> None:
        # shortcut: reports the drive of the backend; point it at the models
        # directory once P1 part 3 configures one.
        self._disk_path = disk_path

    def read(self) -> HardwareRead:
        return HardwareRead(
            os=platform.system(),
            os_version=platform.release(),
            cpu_count=os.cpu_count() or 1,
            ram_total_bytes=_ram_total_bytes(),
            disk_free_bytes=shutil.disk_usage(self._disk_path).free,
            gpus=self._gpus(),
        )

    def _gpus(self) -> list[GpuRead]:
        try:
            result = subprocess.run(
                ["nvidia-smi", *GPU_QUERY],
                capture_output=True,
                text=True,
                timeout=NVIDIA_SMI_TIMEOUT_SECONDS,
                check=True,
            )
        except (FileNotFoundError, subprocess.SubprocessError):
            return []  # no NVIDIA driver: the machine is CPU-only for us
        return parse_nvidia_smi(result.stdout)
