"""The immutable environment of a run (`env_json`) and its SHA-256."""

import hashlib
import json
import platform
import re
import subprocess
import sys
from dataclasses import dataclass
from typing import Any, Protocol

from app.core.settings import BACKEND_DIR
from app.lab.hardware.probe import GPU_QUERY, parse_nvidia_smi, run_nvidia_smi

GIT_TIMEOUT_SECONDS: int = 10
# Older drivers print "Driver Version" / "CUDA Version", newer "KMD" / "CUDA UMD".
DRIVER_RE = re.compile(r"(?:Driver|KMD) Version:\s*(\S+)")
CUDA_RE = re.compile(r"CUDA(?: UMD)? Version:\s*(\S+)")


@dataclass(frozen=True)
class EngineInfo:
    name: str
    version: str
    flags: tuple[str, ...]


@dataclass(frozen=True)
class EnvInfo:
    driver_version: str | None
    cuda_version: str | None
    torch_version: str | None
    gpu_models: list[str]
    commit: str | None
    python_version: str
    os_name: str
    engine: EngineInfo


class EnvSources(Protocol):
    def driver_version(self) -> str | None: ...
    def cuda_version(self) -> str | None: ...
    def torch_version(self) -> str | None: ...
    def gpu_models(self) -> list[str]: ...
    def commit(self) -> str | None: ...
    def python_version(self) -> str: ...
    def os_name(self) -> str: ...


def build_env(sources: EnvSources, engine: EngineInfo) -> EnvInfo:
    return EnvInfo(
        driver_version=sources.driver_version(),
        cuda_version=sources.cuda_version(),
        torch_version=sources.torch_version(),
        gpu_models=sources.gpu_models(),
        commit=sources.commit(),
        python_version=sources.python_version(),
        os_name=sources.os_name(),
        engine=engine,
    )


def env_json(data: dict[str, Any]) -> str:
    """Canonical JSON: sorted keys, no spaces, so the same data hashes the same."""
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def env_hash(data: dict[str, Any]) -> str:
    return hashlib.sha256(env_json(data).encode("utf-8")).hexdigest()


def parse_smi_header(output: str, pattern: re.Pattern[str]) -> str | None:
    match = pattern.search(output)
    return match.group(1) if match else None


class SystemEnvSources:
    """Real sources: `nvidia-smi`, torch if installed, git, the interpreter, the OS."""

    def driver_version(self) -> str | None:
        output = run_nvidia_smi([])
        return None if output is None else parse_smi_header(output, DRIVER_RE)

    def cuda_version(self) -> str | None:
        output = run_nvidia_smi([])
        return None if output is None else parse_smi_header(output, CUDA_RE)

    def torch_version(self) -> str | None:
        try:
            import torch  # optional: only present with the `gpu` extra
        except ImportError:
            return None
        return str(torch.__version__)

    def gpu_models(self) -> list[str]:
        output = run_nvidia_smi(GPU_QUERY)
        return [] if output is None else [g.name for g in parse_nvidia_smi(output)]

    def commit(self) -> str | None:
        try:
            result = subprocess.run(
                ["git", "rev-parse", "--short", "HEAD"],
                cwd=BACKEND_DIR,
                capture_output=True,
                text=True,
                timeout=GIT_TIMEOUT_SECONDS,
                check=True,
            )
        except (FileNotFoundError, subprocess.SubprocessError):
            return None  # not a git checkout, or git is not installed
        return result.stdout.strip() or None

    def python_version(self) -> str:
        return sys.version

    def os_name(self) -> str:
        return f"{platform.system()} {platform.release()}"
