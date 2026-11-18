"""P1.8: which weights the first-start estimate assumes for a repository."""

from app.lab.first_start.weights import choose_weights

from app.lab.catalog.domain import ModelRequirements, WeightFile


def _requirements(
    files: list[WeightFile], total_parameters: int | None = 8_000_000_000
) -> ModelRequirements:
    return ModelRequirements(
        model_id="org/m",
        num_hidden_layers=32,
        num_key_value_heads=8,
        head_dim=128,
        max_position_embeddings=8192,
        gated=False,
        license=None,
        weight_files=files,
        total_parameters=total_parameters,
        active_parameters=total_parameters,
        num_experts=None,
        experts_per_token=None,
    )


def test_choose_weights_given_gguf_files_takes_the_smallest() -> None:
    files = [
        WeightFile("m-Q8_0.gguf", 8_000_000_000, "gguf"),
        WeightFile("m-Q4_K_M.gguf", 4_000_000_000, "gguf"),
    ]

    sizer, name = choose_weights(_requirements(files))

    assert sizer.weight_bytes() == 4_000_000_000
    assert name == "m-Q4_K_M.gguf"


def test_choose_weights_given_gguf_and_safetensors_prefers_gguf() -> None:
    files = [
        WeightFile("model.safetensors", 16_000_000_000, "safetensors"),
        WeightFile("m-Q4_K_M.gguf", 4_000_000_000, "gguf"),
    ]

    sizer, name = choose_weights(_requirements(files))

    assert (sizer.weight_bytes(), name) == (4_000_000_000, "m-Q4_K_M.gguf")


def test_choose_weights_given_safetensors_shards_sums_them() -> None:
    files = [
        WeightFile("model-00001-of-00002.safetensors", 5_000_000_000, "safetensors"),
        WeightFile("model-00002-of-00002.safetensors", 2_000_000_000, "safetensors"),
    ]

    sizer, name = choose_weights(_requirements(files))

    assert sizer.weight_bytes() == 7_000_000_000
    assert name is None


def test_choose_weights_given_only_bin_files_sums_them() -> None:
    files = [
        WeightFile("pytorch_model-1.bin", 3_000_000_000, "bin"),
        WeightFile("pytorch_model-2.bin", 1_000_000_000, "bin"),
    ]

    sizer, name = choose_weights(_requirements(files))

    assert (sizer.weight_bytes(), name) == (4_000_000_000, None)


def test_choose_weights_given_no_files_assumes_16_bit_parameters() -> None:
    sizer, name = choose_weights(_requirements([]))

    assert (sizer.weight_bytes(), name) == (16_000_000_000, None)


def test_choose_weights_given_no_files_and_no_parameter_count_is_unknown() -> None:
    sizer, _ = choose_weights(_requirements([], total_parameters=None))

    assert sizer.weight_bytes() is None
