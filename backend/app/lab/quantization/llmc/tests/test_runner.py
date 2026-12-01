"""lift_export: AutoRound's export folder is moved up into the output folder."""

from pathlib import Path

import pytest

from app.core.errors import DomainError
from app.lab.quantization.llmc.runner import lift_export


def model_folder(path: Path) -> Path:
    path.mkdir(parents=True)
    (path / "config.json").write_text("{}")
    (path / "model.safetensors").write_bytes(b"x")
    return path


def test_lift_given_config_in_the_output_changes_nothing(tmp_path: Path) -> None:
    out = model_folder(tmp_path / "out")
    (out / "extra").mkdir()
    lift_export(out)
    assert sorted(p.name for p in out.iterdir()) == [
        "config.json",
        "extra",
        "model.safetensors",
    ]


def test_lift_given_one_export_subfolder_moves_it_up(tmp_path: Path) -> None:
    out = tmp_path / "out"
    model_folder(out / "m-w4g128")
    lift_export(out)
    assert sorted(p.name for p in out.iterdir()) == ["config.json", "model.safetensors"]


def test_lift_given_an_extra_folder_without_config_lifts_the_model_one(
    tmp_path: Path,
) -> None:
    out = tmp_path / "out"
    model_folder(out / "m-w4g128")
    (out / "logs").mkdir()
    lift_export(out)
    assert (out / "config.json").is_file() and (out / "logs").is_dir()
    assert not (out / "m-w4g128").exists()


@pytest.mark.parametrize("folders", [[], ["a", "b"]])
def test_lift_given_no_or_two_model_folders_raises_quantization_failed(
    tmp_path: Path, folders: list[str]
) -> None:
    out = tmp_path / "out"
    out.mkdir()
    for name in folders:
        model_folder(out / name)
    with pytest.raises(DomainError) as error:
        lift_export(out)
    assert error.value.code == "quantization_failed"
