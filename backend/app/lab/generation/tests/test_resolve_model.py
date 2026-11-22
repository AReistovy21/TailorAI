"""P1.15: which model a generation may load (security: only under the models folder)."""

from pathlib import Path

import pytest

from app.core.errors import NotFoundError, UnprocessableError
from app.lab.engines.capabilities import EngineCapabilities, EngineSpec
from app.lab.generation.domain import ResolvedModel
from app.lab.generation.service import check_model_kind, resolve_model


@pytest.fixture
def models(tmp_path: Path) -> Path:
    file = tmp_path / "org" / "name" / "m.gguf"
    file.parent.mkdir(parents=True)
    file.write_bytes(b"x" * 10)
    return tmp_path


def _no_folder(model_id: str) -> int | None:
    return None


def test_resolve_model_given_a_downloaded_file_returns_its_path_and_size(
    models: Path,
) -> None:
    result = resolve_model(models, "org/name/m.gguf", None, _no_folder)

    assert result == ResolvedModel(str((models / "org/name/m.gguf").resolve()), 10)


def test_resolve_model_given_a_served_name_returns_it_without_a_size(
    models: Path,
) -> None:
    assert resolve_model(models, None, "llama3:8b", _no_folder) == ResolvedModel(
        "llama3:8b", None
    )


@pytest.mark.parametrize(
    "bad",
    [
        "../org/name/m.gguf",
        "/etc/passwd",
        "org\\name\\m.gguf",
        "org/name/../../x",
        "m.gguf",
        "C:/x/y/z.gguf",
    ],
)
def test_resolve_model_given_an_unsafe_path_raises_invalid_model_file(
    models: Path, bad: str
) -> None:
    with pytest.raises(UnprocessableError) as error:
        resolve_model(models, bad, None, _no_folder)

    assert error.value.code == "invalid_model_file"


def test_resolve_model_given_a_missing_file_raises_model_file_not_found(
    models: Path,
) -> None:
    with pytest.raises(NotFoundError) as error:
        resolve_model(models, "org/name/other.gguf", None, _no_folder)

    assert error.value.code == "model_file_not_found"


def _spec(formats: set[str]) -> EngineSpec:
    return EngineSpec(
        "e", "1", EngineCapabilities(frozenset(formats), frozenset(), {}, 0, False)
    )


FILE_ENGINE = _spec({"Q4_K_M"})
SERVER_ENGINE = _spec({"server-defined"})


def test_check_model_kind_given_a_matching_kind_passes() -> None:
    check_model_kind(FILE_ENGINE, "org/name/m.gguf", None)
    check_model_kind(SERVER_ENGINE, None, "llama3:8b")


@pytest.mark.parametrize(
    ("spec", "model_file", "model_name"),
    [
        (FILE_ENGINE, None, "/etc/passwd"),  # a file engine never takes a free name
        (SERVER_ENGINE, "org/name/m.gguf", None),  # a server never gets a host path
    ],
)
def test_check_model_kind_given_the_wrong_kind_raises(
    spec: EngineSpec, model_file: str | None, model_name: str | None
) -> None:
    with pytest.raises(UnprocessableError) as error:
        check_model_kind(spec, model_file, model_name)

    assert error.value.code == "invalid_model_kind"


# --- P1.21: model folders ----------------------------------------------------

FOLDER_ENGINE = _spec({"safetensors"})
MIXED_ENGINE = _spec({"Q4_K_M", "awq"})


def test_resolve_model_given_a_finished_folder_returns_its_path_and_recorded_size(
    models: Path,
) -> None:
    sizes = {"org/name": 1234}

    result = resolve_model(models, "org/name", None, sizes.get)

    assert result == ResolvedModel(str((models / "org" / "name").resolve()), 1234)


def test_resolve_model_given_a_folder_without_a_finished_record_raises_not_found(
    models: Path,
) -> None:
    with pytest.raises(NotFoundError) as error:
        resolve_model(models, "org/name", None, _no_folder)

    assert error.value.code == "model_file_not_found"


def test_resolve_model_given_a_finished_record_but_no_folder_raises_not_found(
    models: Path,
) -> None:
    with pytest.raises(NotFoundError) as error:
        resolve_model(models, "org/gone", None, {"org/gone": 5}.get)

    assert error.value.code == "model_file_not_found"


@pytest.mark.parametrize("bad", ["../name", "org/..", "./name", "org\\x/name"])
def test_resolve_model_given_an_unsafe_folder_raises_invalid_model_file(
    models: Path, bad: str
) -> None:
    with pytest.raises(UnprocessableError) as error:
        resolve_model(models, bad, None, lambda _id: 1)

    assert error.value.code == "invalid_model_file"


def test_check_model_kind_given_a_folder_for_a_folder_engine_passes() -> None:
    check_model_kind(FOLDER_ENGINE, "org/name", None)
    check_model_kind(MIXED_ENGINE, "org/name", None)
    check_model_kind(MIXED_ENGINE, "org/name/m.gguf", None)


@pytest.mark.parametrize(
    ("spec", "model_file"),
    [
        (FILE_ENGINE, "org/name"),  # llama.cpp never gets a folder
        (FOLDER_ENGINE, "org/name/m.gguf"),  # transformers never gets a single file
        (SERVER_ENGINE, "org/name"),
    ],
)
def test_check_model_kind_given_a_file_folder_mismatch_raises(
    spec: EngineSpec, model_file: str
) -> None:
    with pytest.raises(UnprocessableError) as error:
        check_model_kind(spec, model_file, None)

    assert error.value.code == "invalid_model_kind"
