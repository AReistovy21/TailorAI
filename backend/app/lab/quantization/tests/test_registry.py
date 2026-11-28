"""P2.2: plugin contract and registry."""

from pathlib import Path

import pytest

from app.core.errors import NotFoundError
from app.core.jobs.runner import JobContext
from app.lab.quantization.contract import Estimate, PluginMetadata, QuantizerPlugin
from app.lab.quantization.registry import PluginRegistry
from app.lab.recipes.schema import Recipe

META = PluginMetadata(
    method="gguf",
    formats=frozenset({"Q4_K_M"}),
    calibration="optional",
    hardware="cpu",
    typical_seconds=60,
)


class Fake:
    metadata = META

    def can_handle(self, recipe: Recipe) -> bool:
        return recipe.format in META.formats

    def estimate(self, recipe: Recipe) -> Estimate:
        return Estimate(size_bytes=1, seconds=1)

    def execute(self, recipe: Recipe, job: JobContext) -> Path:
        return Path("x")

    def verify(self, artifact: Path) -> bool:
        return True


class NoVerify:
    metadata = META

    def can_handle(self, recipe: Recipe) -> bool:
        return True

    def estimate(self, recipe: Recipe) -> Estimate:
        return Estimate(size_bytes=1, seconds=1)

    def execute(self, recipe: Recipe, job: JobContext) -> Path:
        return Path("x")


def recipe(method: str = "gguf") -> Recipe:
    return Recipe(source_model="a/b", method=method, format="Q4_K_M")


def test_register_given_complete_plugin_is_found_by_recipe() -> None:
    reg = PluginRegistry()
    plugin: QuantizerPlugin = Fake()
    reg.register(plugin)
    assert reg.for_recipe(recipe()) is plugin


def test_register_given_missing_method_fails_at_once() -> None:
    with pytest.raises(TypeError, match="verify"):
        PluginRegistry().register(NoVerify())  # type: ignore[arg-type]


def test_register_given_same_method_twice_fails() -> None:
    reg = PluginRegistry()
    reg.register(Fake())
    with pytest.raises(ValueError):
        reg.register(Fake())


def test_for_recipe_given_no_plugin_raises_not_found() -> None:
    with pytest.raises(NotFoundError):
        PluginRegistry().for_recipe(recipe("awq"))


def test_for_recipe_given_plugin_that_cannot_handle_raises_not_found() -> None:
    reg = PluginRegistry()
    reg.register(Fake())
    with pytest.raises(NotFoundError):
        reg.for_recipe(recipe().model_copy(update={"format": "Q8_0"}))


def test_metadata_given_bad_calibration_rejected() -> None:
    with pytest.raises(ValueError):
        PluginMetadata("m", frozenset({"f"}), "sometimes", "cpu", 1)  # type: ignore[arg-type]


def test_list_metadata_is_sorted_by_method() -> None:
    reg = PluginRegistry()
    reg.register(Fake())
    assert [m.method for m in reg.metadata()] == ["gguf"]


def test_metadata_defaults_label_to_the_method_and_output_to_file() -> None:
    meta = PluginMetadata("gguf", frozenset({"Q4_K_M"}), "none", "cpu", 1)
    assert (meta.label, meta.output) == ("gguf", "file")


def test_metadata_given_an_unknown_output_raises() -> None:
    with pytest.raises(ValueError):
        PluginMetadata("m", frozenset({"f"}), "none", "cpu", 1, output="zip")  # type: ignore[arg-type]
