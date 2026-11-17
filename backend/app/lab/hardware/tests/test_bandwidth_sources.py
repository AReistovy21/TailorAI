from app.lab.hardware.domain import BandwidthSourceName
from app.lab.hardware.sources import (
    BandwidthSource,
    BenchmarkSource,
    LookupSource,
    MeasuredSource,
    resolve_bandwidth,
)

GPU = "NVIDIA GeForce RTX 3060 Laptop GPU"
TABLE = {GPU: 336.0}


def _never() -> float | None:
    raise AssertionError("a weaker source ran after a stronger one answered")


def test_resolve_given_all_sources_prefers_measured_then_benchmark_then_lookup() -> (
    None
):
    lookup = LookupSource(TABLE)

    assert resolve_bandwidth(
        GPU,
        [MeasuredSource({GPU: 310.0}), BenchmarkSource(lambda: 330.0), lookup],
    ) == (310.0, "measured")
    assert resolve_bandwidth(
        GPU, [MeasuredSource({}), BenchmarkSource(lambda: 330.0), lookup]
    ) == (330.0, "benchmark")
    assert resolve_bandwidth(
        GPU, [MeasuredSource({}), BenchmarkSource(lambda: None), lookup]
    ) == (336.0, "lookup")


def test_resolve_given_no_source_answering_returns_none() -> None:
    assert resolve_bandwidth("Unknown", [MeasuredSource({}), LookupSource(TABLE)]) == (
        None,
        None,
    )


def test_resolve_given_a_source_that_answers_does_not_ask_the_next_ones() -> None:
    sources: list[BandwidthSource] = [
        MeasuredSource({GPU: 310.0}),
        BenchmarkSource(_never),
    ]

    assert resolve_bandwidth(GPU, sources) == (310.0, "measured")


def test_resolve_given_a_new_source_class_uses_it_without_changing_the_resolver() -> (
    None
):
    class FixedSource:
        name: BandwidthSourceName = "lookup"

        def bandwidth_gbs(self, gpu_name: str) -> float | None:
            return 123.0

    assert resolve_bandwidth(GPU, [FixedSource()]) == (123.0, "lookup")


def test_benchmark_source_given_known_value_for_the_gpu_does_not_benchmark() -> None:
    source = BenchmarkSource(_never, known={GPU: 330.0})

    assert source.bandwidth_gbs(GPU) == 330.0


def test_lookup_source_given_name_in_other_case_returns_bandwidth() -> None:
    assert LookupSource(TABLE).bandwidth_gbs(
        " nvidia geforce rtx 3060 laptop gpu "
    ) == (336.0)


def test_lookup_source_given_unknown_gpu_returns_none() -> None:
    assert LookupSource(TABLE).bandwidth_gbs("NVIDIA GeForce RTX 9999") is None
