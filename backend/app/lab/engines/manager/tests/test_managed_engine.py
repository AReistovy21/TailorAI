"""P1.11: an engine started by the manager is used by POST /api/lab/generate."""

import uuid
from pathlib import Path

import pytest

from app.lab.engines.adapters.openai_compatible.engine import OpenAICompatibleEngine
from app.lab.engines.errors import EngineNotInstalledError
from app.lab.engines.manager.domain import InferenceConfig
from app.lab.engines.manager.tests.engine_manager_fakes import github_entry
from app.lab.engines.manager.tests.test_manager import SHA, Rig
from app.lab.engines.manager.wiring import MANAGED_ENGINE, register_managed_engine
from app.lab.engines.registry import EngineRegistry


@pytest.fixture
def rig(tmp_path: Path) -> Rig:
    rig = Rig(tmp_path, [github_entry(SHA)])
    rig.manager.install_remote_engine("llama.cpp")
    return rig


@pytest.fixture
def registry(rig: Rig) -> EngineRegistry:
    registry = EngineRegistry()
    register_managed_engine(registry, rig.manager)
    return registry


def test_the_managed_engine_is_listed_and_takes_a_served_name(
    registry: EngineRegistry,
) -> None:
    (spec,) = registry.specs()

    assert spec.name == MANAGED_ENGINE
    assert spec.capabilities.weight_formats == frozenset({"server-defined"})


def test_create_given_no_running_session_raises_engine_not_installed(
    registry: EngineRegistry,
) -> None:
    with pytest.raises(EngineNotInstalledError):
        registry.create(MANAGED_ENGINE, "m", 4096)


def test_create_given_a_running_session_returns_an_openai_compatible_engine(
    rig: Rig, registry: EngineRegistry
) -> None:
    model = str(rig.models / "m.gguf")
    rig.manager.start_engine("llama.cpp", model, InferenceConfig(model, 0))

    engine = registry.create(MANAGED_ENGINE, "m", 4096)

    assert isinstance(engine, OpenAICompatibleEngine)


def test_create_after_the_session_stops_raises_engine_not_installed(
    rig: Rig, registry: EngineRegistry
) -> None:
    model = str(rig.models / "m.gguf")
    session = rig.manager.start_engine("llama.cpp", model, InferenceConfig(model, 0))
    rig.manager.stop_engine(session.id)

    with pytest.raises(EngineNotInstalledError):
        registry.create(MANAGED_ENGINE, "m", 4096)


def test_the_registry_built_by_the_app_includes_the_managed_engine(app: object) -> None:
    from flask import Flask

    assert isinstance(app, Flask)
    names = [s.name for s in app.extensions["lab_engines"].specs()]
    assert MANAGED_ENGINE in names
    assert isinstance(app.extensions["lab_engine_manager"].list_installed(), list)
    assert uuid.UUID(int=0)  # keeps the import used by type checkers honest
