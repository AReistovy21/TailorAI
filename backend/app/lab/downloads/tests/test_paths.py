"""P1.6: a downloaded file can only land inside <data dir>/models."""

from pathlib import Path

import pytest

from app.lab.downloads.paths import UnsafePathError, safe_destination


def test_safe_destination_given_plain_names_returns_path_under_the_root(
    tmp_path: Path,
) -> None:
    result = safe_destination(tmp_path, "org/name", "model-Q4_K_M.gguf")

    assert result == tmp_path.resolve() / "org" / "name" / "model-Q4_K_M.gguf"


def test_safe_destination_given_a_subfolder_in_the_repo_keeps_it(
    tmp_path: Path,
) -> None:
    result = safe_destination(tmp_path, "org/name", "sub/model.safetensors")

    assert result == tmp_path.resolve() / "org" / "name" / "sub" / "model.safetensors"


@pytest.mark.parametrize(
    "file_name",
    [
        "../x.gguf",
        "a/../../x.gguf",
        "/abs.gguf",
        "C:\\x.gguf",
        "a\\b.gguf",
        "",
        ".",
        "a//b.gguf",
        "x\0.gguf",
    ],
)
def test_safe_destination_given_hostile_file_name_raises(
    tmp_path: Path, file_name: str
) -> None:
    with pytest.raises(UnsafePathError):
        safe_destination(tmp_path, "org/name", file_name)


@pytest.mark.parametrize("model_id", ["../name", "org/..", "./x", "org/.", "org"])
def test_safe_destination_given_hostile_model_id_raises(
    tmp_path: Path, model_id: str
) -> None:
    with pytest.raises(UnsafePathError):
        safe_destination(tmp_path, model_id, "model.gguf")


def test_safe_destination_given_a_symlink_out_of_the_root_raises(
    tmp_path: Path,
) -> None:
    root = tmp_path / "models"
    outside = tmp_path / "outside"
    (root / "org").mkdir(parents=True)
    outside.mkdir()
    try:
        (root / "org" / "name").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("this account cannot create symbolic links")

    with pytest.raises(UnsafePathError):
        safe_destination(root, "org/name", "model.gguf")


@pytest.mark.parametrize(
    "file_name",
    [
        "CON",
        "con.json",
        "NUL.safetensors",
        "aux",
        "PRN.txt",
        "COM1",
        "lpt9.bin",
        "CONIN$",
        "nul .json",
        "sub/CON.json",
    ],
)
def test_safe_destination_given_a_windows_device_name_raises_on_every_os(
    tmp_path: Path, file_name: str
) -> None:
    with pytest.raises(UnsafePathError):
        safe_destination(tmp_path, "org/name", file_name)


@pytest.mark.parametrize("model_id", ["con/name", "org/NUL", "org/aux.json"])
def test_safe_destination_given_a_device_name_in_the_model_id_raises(
    tmp_path: Path, model_id: str
) -> None:
    with pytest.raises(UnsafePathError):
        safe_destination(tmp_path, model_id, "model.gguf")


@pytest.mark.parametrize(
    "file_name", ["CONFIG.json", "console.txt", "com10.bin", "nul_x"]
)
def test_safe_destination_given_names_that_only_look_like_devices_accepts_them(
    tmp_path: Path, file_name: str
) -> None:
    assert safe_destination(tmp_path, "org/name", file_name).name == file_name
