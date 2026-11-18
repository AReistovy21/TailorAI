"""Hand-computed cases of the fit estimate (P1.7). Numbers are in the comments."""

import pytest

from app.lab.fit.estimate import (
    FitOptions,
    MachineShape,
    ModelShape,
    Verdict,
    estimate_fit,
)
from app.lab.fit.weights import FileSize, Unquantized

GIB = 1024**3
OVERHEAD = GIB  # DEFAULT_MEMORY_OVERHEAD_BYTES of the engine declaration

# 32 layers, 8 KV heads, head_dim 128: KV at context 4096, 16 bit
# = 2 * 32 * 8 * 128 * 4096 * 2 bytes = 536_870_912.
KV_4096_16 = 536_870_912


def _dense(weights: FileSize | Unquantized) -> ModelShape:
    return ModelShape(
        num_hidden_layers=32,
        num_key_value_heads=8,
        head_dim=128,
        weights=weights,
        total_parameters=8_000_000_000,
        active_parameters=8_000_000_000,
    )


def _machine(
    gpu_free: int = 24 * GIB,
    gpu_bw: float | None = 1000.0,
    ram: int = 64 * GIB,
    disk: int = 100_000_000_000,
) -> MachineShape:
    return MachineShape(
        gpu_free_bytes=gpu_free,
        gpu_bandwidth_gbs=gpu_bw,
        ram_bytes=ram,
        ram_bandwidth_gbs=50.0,
        disk_free_bytes=disk,
    )


def test_weights_given_real_file_returns_its_size() -> None:
    assert FileSize(5_000_000_000).weight_bytes() == 5_000_000_000


def test_weights_given_unquantized_returns_parameters_times_bits() -> None:
    assert Unquantized(8_000_000_000, 16).weight_bytes() == 16_000_000_000
    assert Unquantized(8_000_000_000, 4).weight_bytes() == 4_000_000_000


def test_weights_given_unknown_parameters_returns_none() -> None:
    assert Unquantized(None, 16).weight_bytes() is None


def test_estimate_given_dense_model_on_big_gpu_is_all_gpu() -> None:
    result = estimate_fit(_dense(FileSize(5_000_000_000)), _machine(), FitOptions())

    assert result.verdict is Verdict.ALL_GPU
    assert result.weight_bytes == 5_000_000_000
    assert result.kv_cache_bytes == KV_4096_16
    assert result.overhead_bytes == OVERHEAD
    assert result.required_bytes == 6_610_612_736  # 5e9 + KV + 1 GiB
    assert (result.gpu_layers, result.total_layers) == (32, 32)
    assert result.tokens_per_second == pytest.approx(200.0)  # 1000e9 / 5e9
    assert result.disk_ok is True
    assert result.estimated is True


def test_estimate_given_moe_reads_active_bytes_but_holds_total_bytes() -> None:
    model = ModelShape(
        num_hidden_layers=48,
        num_key_value_heads=4,
        head_dim=128,
        weights=FileSize(18_000_000_000),
        total_parameters=30_000_000_000,
        active_parameters=3_000_000_000,
    )

    result = estimate_fit(model, _machine(), FitOptions())

    assert result.kv_cache_bytes == 402_653_184  # 2 * 48 * 4 * 128 * 4096 * 2
    assert result.required_bytes == 19_476_395_008  # memory uses all 18e9 bytes
    # speed reads only the active share: 18e9 * 3/30 = 1.8e9 bytes per token
    assert result.tokens_per_second == pytest.approx(555.5556, rel=1e-4)


def test_estimate_given_context_and_kv_bits_scales_the_kv_cache() -> None:
    model = _dense(FileSize(5_000_000_000))

    wide = estimate_fit(model, _machine(), FitOptions(context=8192, kv_bits=8))
    narrow = estimate_fit(model, _machine(), FitOptions(context=4096, kv_bits=8))

    assert wide.kv_cache_bytes == 536_870_912  # 2 * 32 * 8 * 128 * 8192 * 1
    assert narrow.kv_cache_bytes == 268_435_456


def test_estimate_given_small_gpu_offloads_part_of_the_layers() -> None:
    # budget = 12 GiB - 1 GiB = 11_811_160_064; model = 20e9 + KV = 20_536_870_912;
    # gpu layers = floor(32 * 11_811_160_064 / 20_536_870_912) = 18.
    # per layer 20e9 / 32 = 625e6 bytes; time = 18 * 625e6 / 1000e9 + 14 * 625e6 / 50e9
    # = 0.01125 + 0.175 = 0.18625 s, so 5.3691 tokens/s.
    result = estimate_fit(
        _dense(FileSize(20_000_000_000)), _machine(gpu_free=12 * GIB), FitOptions()
    )

    assert result.verdict is Verdict.HYBRID
    assert (result.gpu_layers, result.total_layers) == (18, 32)
    assert result.tokens_per_second == pytest.approx(5.3691, rel=1e-3)


def test_estimate_given_no_gpu_runs_on_cpu_as_hybrid_with_zero_gpu_layers() -> None:
    result = estimate_fit(
        _dense(FileSize(5_000_000_000)),
        _machine(gpu_free=0, gpu_bw=None),
        FitOptions(),
    )

    assert result.verdict is Verdict.HYBRID
    assert result.gpu_layers == 0
    assert result.tokens_per_second == pytest.approx(10.0)  # 50e9 / 5e9


def test_estimate_given_more_than_vram_plus_ram_is_too_big() -> None:
    # needs 100e9 + KV + 1 GiB = 101_610_612_736 > 12 GiB + 64 GiB = 81_604_378_624
    result = estimate_fit(
        _dense(FileSize(100_000_000_000)), _machine(gpu_free=12 * GIB), FitOptions()
    )

    assert result.verdict is Verdict.TOO_BIG
    assert result.gpu_layers == 0
    assert result.tokens_per_second is None


def test_estimate_given_unknown_weights_is_unknown_with_a_reason() -> None:
    result = estimate_fit(_dense(Unquantized(None, 16)), _machine(), FitOptions())

    assert result.verdict is Verdict.UNKNOWN
    assert result.weight_bytes is None
    assert result.required_bytes is None
    assert result.tokens_per_second is None
    assert result.disk_ok is None
    assert result.reason


def test_estimate_given_missing_gpu_bandwidth_has_no_speed() -> None:
    result = estimate_fit(
        _dense(FileSize(5_000_000_000)), _machine(gpu_bw=None), FitOptions()
    )

    assert result.verdict is Verdict.ALL_GPU
    assert result.tokens_per_second is None


def test_estimate_given_full_disk_flags_disk_but_keeps_the_verdict() -> None:
    result = estimate_fit(
        _dense(FileSize(5_000_000_000)), _machine(disk=4_000_000_000), FitOptions()
    )

    assert result.verdict is Verdict.ALL_GPU
    assert result.disk_ok is False


@pytest.mark.parametrize(
    "options",
    [FitOptions(context=0), FitOptions(kv_bits=0), FitOptions(overhead_bytes=-1)],
)
def test_estimate_given_invalid_options_raises_value_error(
    options: FitOptions,
) -> None:
    with pytest.raises(ValueError):
        estimate_fit(_dense(FileSize(5_000_000_000)), _machine(), options)
