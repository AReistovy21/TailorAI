"""P3.4: the immutable `env_json` of a run and its SHA-256.

The expected hash is worked out outside the code: SHA-256 of the canonical JSON
(sorted keys, no spaces) `{"a":1,"b":"x"}`.
"""

import dataclasses
import json

import pytest

from app.lab.evaluation.repro.env import (
    EngineInfo,
    EnvInfo,
    build_env,
    env_hash,
    env_json,
)

HASH_OF_A1_BX = "ecf9e98ec0641e23113ff3ce8bdc78d0ddd249886517fd4a7f68cc83d4e65667"


class Sources:
    """A fake of the machine: every call answers from the constructor arguments."""

    def __init__(self, commit: str | None = "abc1234", driver: str | None = "621.1"):
        self._commit, self._driver = commit, driver

    def driver_version(self) -> str | None:
        return self._driver

    def cuda_version(self) -> str | None:
        return "13.0"

    def torch_version(self) -> str | None:
        return "2.14.1"

    def gpu_models(self) -> list[str]:
        return ["NVIDIA GeForce RTX 3060 Laptop GPU"]

    def commit(self) -> str | None:
        return self._commit

    def python_version(self) -> str:
        return "3.14.9"

    def os_name(self) -> str:
        return "Windows 11"


ENGINE = EngineInfo(name="llama.cpp", version="b12785", flags=("-ngl", "99"))


def test_env_json_is_canonical_sorted_and_compact() -> None:
    assert env_json({"b": "x", "a": 1}) == '{"a":1,"b":"x"}'


def test_env_hash_given_the_hand_worked_example_matches() -> None:
    assert env_hash({"b": "x", "a": 1}) == HASH_OF_A1_BX


def test_env_hash_ignores_the_key_order() -> None:
    assert env_hash({"a": 1, "b": 2}) == env_hash({"b": 2, "a": 1})


def test_env_hash_given_one_changed_value_differs() -> None:
    assert env_hash({"a": 1}) != env_hash({"a": 2})


def test_build_env_collects_every_source_and_the_engine() -> None:
    env = build_env(Sources(), ENGINE)
    data = json.loads(env_json(dataclasses.asdict(env)))
    assert data["driver_version"] == "621.1"
    assert data["cuda_version"] == "13.0"
    assert data["torch_version"] == "2.14.1"
    assert data["gpu_models"] == ["NVIDIA GeForce RTX 3060 Laptop GPU"]
    assert data["commit"] == "abc1234"
    assert data["engine"] == {
        "name": "llama.cpp",
        "version": "b12785",
        "flags": ["-ngl", "99"],
    }


def test_build_env_given_a_missing_source_records_null_not_an_error() -> None:
    env = build_env(Sources(commit=None, driver=None), ENGINE)
    assert env.commit is None and env.driver_version is None


def test_env_info_is_immutable() -> None:
    env = build_env(Sources(), ENGINE)
    with pytest.raises(dataclasses.FrozenInstanceError):
        env.commit = "other"  # type: ignore[misc]  # proving the dataclass is frozen


def test_the_same_machine_gives_the_same_hash_twice() -> None:
    first = env_hash(dataclasses.asdict(build_env(Sources(), ENGINE)))
    second = env_hash(dataclasses.asdict(build_env(Sources(), ENGINE)))
    assert first == second and len(first) == 64


def test_the_hash_changes_when_the_commit_changes() -> None:
    one = env_hash(dataclasses.asdict(build_env(Sources(commit="aaa"), ENGINE)))
    two = env_hash(dataclasses.asdict(build_env(Sources(commit="bbb"), ENGINE)))
    assert one != two


def test_env_info_type_is_exported() -> None:
    assert dataclasses.is_dataclass(EnvInfo)
