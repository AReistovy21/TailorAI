import subprocess
from unittest.mock import patch

from app.lab.hardware.probe import SystemProbe, parse_nvidia_smi, ram_available_bytes


def test_parse_nvidia_smi_given_two_gpus_returns_both() -> None:
    output = "NVIDIA GeForce RTX 3060 Laptop GPU, 6144, 5900\nNVIDIA A2, 15356, 15000\n"

    gpus = parse_nvidia_smi(output)

    assert [(g.name, g.vram_total_mb, g.vram_free_mb) for g in gpus] == [
        ("NVIDIA GeForce RTX 3060 Laptop GPU", 6144, 5900),
        ("NVIDIA A2", 15356, 15000),
    ]


def test_parse_nvidia_smi_given_name_with_comma_keeps_the_name() -> None:
    gpus = parse_nvidia_smi("Tesla T4, rev 2, 15360, 15000")

    assert gpus[0].name == "Tesla T4, rev 2"


def test_parse_nvidia_smi_given_malformed_or_empty_output_returns_nothing() -> None:
    assert parse_nvidia_smi("") == []
    assert parse_nvidia_smi("NVIDIA-SMI has failed\n[N/A], [N/A], [N/A]") == []


def test_system_probe_given_no_nvidia_smi_reports_cpu_only_machine() -> None:
    with patch("subprocess.run", side_effect=FileNotFoundError):
        hardware = SystemProbe().read()

    assert hardware.gpus == []
    assert hardware.ram_total_bytes > 0
    assert hardware.disk_free_bytes > 0
    assert hardware.cpu_count >= 1


def test_system_probe_given_failing_nvidia_smi_reports_cpu_only_machine() -> None:
    failure = subprocess.CalledProcessError(9, "nvidia-smi")
    with patch("subprocess.run", side_effect=failure):
        assert SystemProbe().read().gpus == []


def test_ram_available_bytes_is_positive_and_below_total() -> None:
    available = ram_available_bytes()
    assert 0 < available <= SystemProbe().read().ram_total_bytes
