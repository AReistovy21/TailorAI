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
