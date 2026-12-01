"""P3.4: the real readers on this machine return the right types and never raise."""

import shutil

import pytest

from app.lab.evaluation.repro.env import (
    CUDA_RE,
    DRIVER_RE,
    SystemEnvSources,
    parse_smi_header,
)
from app.lab.hardware.domain import GpuSample
from app.lab.hardware.probe import NvidiaSmiTelemetry

needs_nvidia_smi = pytest.mark.skipif(
    shutil.which("nvidia-smi") is None, reason="nvidia-smi is not installed here"
)


def test_header_given_old_and_new_driver_formats_reads_driver_and_cuda() -> None:
    old = "| NVIDIA-SMI 550.54   Driver Version: 550.54   CUDA Version: 12.4 |"
    new = "| NVIDIA-SMI 621.01   KMD Version: 621.01   CUDA UMD Version: 13.5 |"
    assert parse_smi_header(old, DRIVER_RE) == "550.54"
    assert parse_smi_header(old, CUDA_RE) == "12.4"
    assert parse_smi_header(new, DRIVER_RE) == "621.01"
    assert parse_smi_header(new, CUDA_RE) == "13.5"
    assert parse_smi_header("garbage", CUDA_RE) is None


@needs_nvidia_smi
def test_nvidia_smi_telemetry_on_this_machine_returns_samples() -> None:
    samples = NvidiaSmiTelemetry().read()
    assert samples and all(isinstance(s, GpuSample) for s in samples)


@needs_nvidia_smi
def test_system_env_sources_on_this_machine_reads_the_gpu() -> None:
    sources = SystemEnvSources()
    assert isinstance(sources.driver_version(), str)
    assert isinstance(sources.cuda_version(), str)
    models = sources.gpu_models()
    assert models and all(isinstance(name, str) for name in models)


def test_system_env_sources_never_raise_without_a_gpu_either() -> None:
    sources = SystemEnvSources()
    torch_version = sources.torch_version()
    commit = sources.commit()
    assert torch_version is None or isinstance(torch_version, str)
    assert commit is None or isinstance(commit, str)
    assert isinstance(sources.python_version(), str) and sources.os_name()
