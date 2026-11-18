import importlib
import logging
import sys
import uuid
from pathlib import Path
from types import ModuleType

import pytest

from app.lab.engines.builtin import build_registry
from app.lab.engines.discovery import discover_adapters
from app.lab.engines.registry import EngineRegistry

SPEC_SOURCE = """
from app.lab.engines.capabilities import EngineCapabilities, EngineSpec

def register(registry):
    registry.register(
        EngineSpec(
            name="{name}",
            version="1",
            capabilities=EngineCapabilities(
                weight_formats=frozenset({{"GGUF"}}),
                kv_cache_types=frozenset({{"f16"}}),
                min_gpu_arch={{}},
                max_token_probabilities=0,
                supports_tool_calls=False,
            ),
        )
    )
    registry.register_factory("{name}", lambda model, context: None)
"""


def _package(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, **adapters: str) -> ModuleType:
    """Build a throwaway adapters package: one sub-package per keyword, body as value."""
    name = f"adapters_{uuid.uuid4().hex}"
    root = tmp_path / name
    root.mkdir()
    (root / "__init__.py").write_text("")
    for adapter, source in adapters.items():
        folder = root / adapter
        folder.mkdir()
        (folder / "__init__.py").write_text(source)
    monkeypatch.syspath_prepend(str(tmp_path))
    return importlib.import_module(name)


def test_discover_given_two_adapters_registers_both(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    package = _package(
        tmp_path,
        monkeypatch,
        alpha=SPEC_SOURCE.format(name="alpha"),
        beta=SPEC_SOURCE.format(name="beta"),
    )
    registry = EngineRegistry()

    discover_adapters(registry, package)

    assert [spec.name for spec in registry.specs()] == ["alpha", "beta"]
    assert registry.is_installed("alpha")
    assert registry.is_installed("beta")


def test_discover_given_empty_package_registers_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    registry = EngineRegistry()

    discover_adapters(registry, _package(tmp_path, monkeypatch))

    assert registry.specs() == []


def test_discover_given_adapter_without_register_skips_it_and_logs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    package = _package(
        tmp_path,
        monkeypatch,
        good=SPEC_SOURCE.format(name="good"),
        mute="VALUE = 1",
    )
    registry = EngineRegistry()

    with caplog.at_level(logging.WARNING):
        discover_adapters(registry, package)

    assert [spec.name for spec in registry.specs()] == ["good"]
    assert "mute" in caplog.text


def test_discover_given_adapter_that_fails_to_import_keeps_the_others(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    package = _package(
        tmp_path,
        monkeypatch,
        good=SPEC_SOURCE.format(name="good"),
        broken="import module_that_does_not_exist",
    )
    registry = EngineRegistry()

    with caplog.at_level(logging.WARNING):
        discover_adapters(registry, package)

    assert [spec.name for spec in registry.specs()] == ["good"]
    assert "broken" in caplog.text


def test_discover_given_adapter_whose_register_raises_keeps_the_others(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    package = _package(
        tmp_path,
        monkeypatch,
        good=SPEC_SOURCE.format(name="good"),
        explodes="def register(registry):\n    raise RuntimeError('boom')\n",
    )
    registry = EngineRegistry()

    with caplog.at_level(logging.WARNING):
        discover_adapters(registry, package)

    assert [spec.name for spec in registry.specs()] == ["good"]
    assert "explodes" in caplog.text


def test_discover_given_two_adapters_declaring_the_same_engine_keeps_the_first(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    package = _package(
        tmp_path,
        monkeypatch,
        a_first=SPEC_SOURCE.format(name="same"),
        b_second=SPEC_SOURCE.format(name="same"),
    )
    registry = EngineRegistry()

    with caplog.at_level(logging.WARNING):
        discover_adapters(registry, package)

    assert [spec.name for spec in registry.specs()] == ["same"]
    assert "b_second" in caplog.text


def test_build_registry_finds_llama_cpp_through_the_adapters_package() -> None:
    registry = build_registry()

    assert "llama.cpp" in [spec.name for spec in registry.specs()]
    assert "app.lab.engines.adapters.llama_cpp" in sys.modules
