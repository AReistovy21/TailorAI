"""Hardware of this machine, with the standard library only.

Same field names as the server's hardware schema. Run as a script by the
`hardware_probe` job: it prints the hardware as one JSON line.
"""

import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path


def _ram_bytes() -> int:
    if sys.platform == "win32":
        import ctypes

        class MemoryStatus(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        status = MemoryStatus()
        status.dwLength = ctypes.sizeof(MemoryStatus)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
        return int(status.ullTotalPhys)
    return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")


def _gpus() -> list[dict[str, object]]:
    """NVIDIA GPUs from `nvidia-smi`; empty without the driver."""
    binary = shutil.which("nvidia-smi")
    if binary is None:
        return []
    try:
        out = subprocess.run(
            [
                binary,
                "--query-gpu=name,memory.total,memory.free",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=10,
            check=True,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return []  # a broken driver means no usable GPU, not a failed probe
    gpus: list[dict[str, object]] = []
    for row in out.splitlines():
        parts = [p.strip() for p in row.split(",")]
        if len(parts) == 3 and parts[1].isdigit() and parts[2].isdigit():
            gpus.append(
                {
                    "name": parts[0][:200],
                    "vramTotalMb": int(parts[1]),
                    "vramFreeMb": int(parts[2]),
                }
            )
    return gpus[:16]


def read_hardware() -> dict[str, object]:
    """OS, CPU count, RAM, free disk under the home folder and NVIDIA GPUs."""
    return {
        "os": platform.system()[:200],
        "osVersion": platform.release()[:200],
        "cpuCount": os.cpu_count() or 0,
        "ramTotalBytes": _ram_bytes(),
        "diskFreeBytes": shutil.disk_usage(Path.home()).free,
        "gpus": _gpus(),
    }


if __name__ == "__main__":
    print(json.dumps(read_hardware()))
