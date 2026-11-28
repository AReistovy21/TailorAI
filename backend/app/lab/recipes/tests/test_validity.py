"""P2.3: a recipe is valid only inside engine capabilities, GPU and goal."""

from app.lab.engines.capabilities import EngineCapabilities
from app.lab.quantization.contract import Estimate, PluginMetadata
from app.lab.recipes.schema import Recipe
from app.lab.recipes.validity import Goal, RecipeValidity, check_recipe

CAPS = EngineCapabilities(
    weight_formats=frozenset({"Q4_K_M", "FP8"}),
    kv_cache_types=frozenset({"f16"}),
    min_gpu_arch={"FP8": (8, 9)},
    max_token_probabilities=0,
    supports_tool_calls=False,
)


def meta(calibration: str = "none") -> PluginMetadata:
    return PluginMetadata(
        method="m",
        formats=frozenset({"Q4_K_M", "FP8", "IQ4_XS"}),
        calibration=calibration,  # type: ignore[arg-type]
        hardware="cpu",
        typical_seconds=1,
    )


def recipe(fmt: str = "Q4_K_M", dataset: str | None = None) -> Recipe:
    return Recipe(
        source_model="a/b", method="m", format=fmt, calibration_dataset=dataset
    )


def check(
    r: Recipe,
    m: PluginMetadata | None = None,
    arch: tuple[int, int] | None = (8, 6),
    size: int = 100,
    goal: Goal | None = None,
) -> RecipeValidity:
    return check_recipe(
        r, CAPS, m or meta(), arch, Estimate(size_bytes=size, seconds=1), goal or Goal()
    )


def test_check_given_everything_inside_limits_is_valid() -> None:
    assert check(recipe()) == RecipeValidity(True, ())


def test_check_given_format_the_engine_lacks_is_invalid_with_reason() -> None:
    result = check(recipe("IQ4_XS"))
    assert result.valid is False
    assert result.reasons == ("The engine does not support the IQ4_XS format.",)


def test_check_given_format_the_plugin_lacks_is_invalid_with_reason() -> None:
    result = check(recipe("Q8_0"))
    assert result.valid is False
    assert any("plugin" in reason for reason in result.reasons)


def test_check_given_gpu_below_minimum_is_invalid_with_reason() -> None:
    result = check(recipe("FP8"), arch=(8, 6))
    assert result.valid is False
    assert "8.9" in result.reasons[0]


def test_check_given_required_calibration_without_dataset_is_invalid() -> None:
    result = check(recipe(), meta("required"))
    assert result.valid is False
    assert "calibration" in result.reasons[0]


def test_check_given_required_calibration_with_dataset_is_valid() -> None:
    assert check(recipe(dataset="wiki"), meta("required")).valid is True


def test_check_given_estimate_above_goal_size_is_invalid_with_reason() -> None:
    result = check(recipe(), size=200, goal=Goal(max_size_bytes=100))
    assert result.valid is False
    assert "200" in result.reasons[0] and "100" in result.reasons[0]


def test_check_given_estimate_within_goal_size_is_valid() -> None:
    assert check(recipe(), size=100, goal=Goal(max_size_bytes=100)).valid is True


def test_check_given_several_problems_lists_every_reason() -> None:
    result = check(
        recipe("Q8_0"), meta("required"), size=5, goal=Goal(max_size_bytes=1)
    )
    # engine lacks Q8_0, plugin lacks Q8_0, no calibration dataset, too big
    assert len(result.reasons) == 4


def cuda_meta() -> PluginMetadata:
    return PluginMetadata(
        method="m",
        formats=frozenset({"Q4_K_M"}),
        calibration="none",
        hardware="cuda",
        typical_seconds=1,
    )


def test_check_given_a_cuda_plugin_and_no_gpu_is_invalid_with_reason() -> None:
    result = check(recipe(), cuda_meta(), arch=None)
    assert result.valid is False
    assert "The m plugin needs an NVIDIA GPU." in result.reasons


def test_check_given_a_cuda_plugin_and_a_gpu_is_valid() -> None:
    assert check(recipe(), cuda_meta(), arch=(8, 6)).valid is True


def test_check_given_a_cpu_plugin_and_no_gpu_is_valid() -> None:
    assert check(recipe(), arch=None).valid is True
