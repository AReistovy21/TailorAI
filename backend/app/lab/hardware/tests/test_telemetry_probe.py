"""P3.4: GPU telemetry read from `nvidia-smi` (hand-written output lines)."""

from app.lab.hardware.domain import GpuSample
from app.lab.hardware.probe import TELEMETRY_QUERY, parse_telemetry


def test_query_asks_for_memory_utilization_temperature_and_power() -> None:
    query = " ".join(TELEMETRY_QUERY)
    for field in ("memory.used", "utilization.gpu", "temperature.gpu", "power.draw"):
        assert field in query
    assert "csv,noheader,nounits" in query


def test_parse_given_one_gpu_line_reads_the_four_values() -> None:
    line = "1234, 37, 55, 41.50\n"
    assert parse_telemetry(line) == [
        GpuSample(
            memory_used_mb=1234, utilization_pct=37, temperature_c=55, power_w=41.5
        )
    ]


def test_parse_given_two_gpus_keeps_one_sample_each_in_order() -> None:
    samples = parse_telemetry("100, 1, 30, 10.0\n200, 2, 31, 11.5\n")
    assert [s.memory_used_mb for s in samples] == [100, 200]


def test_parse_given_a_value_the_gpu_does_not_report_leaves_it_none() -> None:
    # nvidia-smi prints "[N/A]" for a sensor the card does not have
    samples = parse_telemetry("512, 5, 40, [N/A]\n")
    assert samples == [
        GpuSample(memory_used_mb=512, utilization_pct=5, temperature_c=40, power_w=None)
    ]


def test_parse_given_a_malformed_line_skips_only_that_line() -> None:
    samples = parse_telemetry("garbage\n100, 1, 30, 10.0\n1, 2\n")
    assert len(samples) == 1 and samples[0].memory_used_mb == 100


def test_parse_given_empty_output_gives_no_samples() -> None:
    assert parse_telemetry("") == []
