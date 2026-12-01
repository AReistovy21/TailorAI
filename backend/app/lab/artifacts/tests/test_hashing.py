"""P2.7: an artifact is a file or a folder; a folder is hashed through a manifest."""

import hashlib
import os
import subprocess
from pathlib import Path

import pytest

from app.core.errors import DomainError
from app.lab.artifacts.hashing import hash_artifact


def make_folder(root: Path, files: dict[str, bytes]) -> Path:
    for name, content in files.items():
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    return root


def test_hash_given_a_file_is_its_sha256_and_size(tmp_path: Path) -> None:
    f = tmp_path / "m.gguf"
    f.write_bytes(b"abc")
    digest = hash_artifact(f)
    assert digest.sha256 == hashlib.sha256(b"abc").hexdigest()
    assert (digest.size_bytes, digest.is_folder) == (3, False)


def test_hash_given_a_folder_sums_sizes_and_flags_it(tmp_path: Path) -> None:
    folder = make_folder(
        tmp_path / "a", {"config.json": b"{}", "w/x.safetensors": b"1234"}
    )
    digest = hash_artifact(folder)
    assert (digest.size_bytes, digest.is_folder) == (6, True)
    assert len(digest.sha256) == 64


def test_hash_given_same_files_in_another_folder_is_equal(tmp_path: Path) -> None:
    files = {"b.json": b"2", "a.safetensors": b"1"}
    first = make_folder(tmp_path / "one", files)
    second = make_folder(tmp_path / "two", dict(reversed(list(files.items()))))
    assert hash_artifact(first).sha256 == hash_artifact(second).sha256


def test_hash_given_one_changed_byte_differs(tmp_path: Path) -> None:
    one = make_folder(tmp_path / "one", {"a": b"1", "b": b"2"})
    two = make_folder(tmp_path / "two", {"a": b"1", "b": b"3"})
    assert hash_artifact(one).sha256 != hash_artifact(two).sha256


def test_hash_given_a_renamed_file_differs(tmp_path: Path) -> None:
    one = make_folder(tmp_path / "one", {"a": b"1"})
    two = make_folder(tmp_path / "two", {"b": b"1"})
    assert hash_artifact(one).sha256 != hash_artifact(two).sha256


def test_hash_given_an_empty_folder_raises(tmp_path: Path) -> None:
    (tmp_path / "empty").mkdir()
    with pytest.raises(DomainError) as err:
        hash_artifact(tmp_path / "empty")
    assert err.value.code == "artifact_empty"


def test_hash_given_a_symlink_in_the_folder_raises(tmp_path: Path) -> None:
    folder = make_folder(tmp_path / "a", {"real": b"1"})
    try:
        (folder / "link").symlink_to(folder / "real")
    except OSError:
        pytest.skip("symlinks are not allowed on this machine")
    with pytest.raises(DomainError) as err:
        hash_artifact(folder)
    assert err.value.code == "artifact_unsafe"


def test_hash_given_a_junction_in_the_folder_raises(tmp_path: Path) -> None:
    if os.name != "nt":
        pytest.skip("junctions exist only on Windows")
    outside = make_folder(tmp_path / "outside", {"secret.txt": b"1234567"})
    folder = make_folder(tmp_path / "a", {"a.txt": b"12"})
    done = subprocess.run(
        ["cmd", "/c", "mklink", "/J", str(folder / "jn"), str(outside)],
        capture_output=True,
    )
    if done.returncode != 0:
        pytest.skip("junctions are not allowed on this machine")
    with pytest.raises(DomainError) as err:
        hash_artifact(folder)
    assert err.value.code == "artifact_unsafe"


def test_hash_given_a_control_character_in_a_name_raises(tmp_path: Path) -> None:
    folder = tmp_path / "a"
    folder.mkdir()
    try:
        (folder / "x\ny").write_bytes(b"1")
    except OSError:
        pytest.skip("this file system refuses control characters in names")
    with pytest.raises(DomainError) as err:
        hash_artifact(folder)
    assert err.value.code == "artifact_unsafe"


@pytest.mark.parametrize("target", ["file", "folder"])
def test_hash_given_a_symlink_as_the_artifact_raises(
    tmp_path: Path, target: str
) -> None:
    folder = make_folder(tmp_path / "real", {"a.txt": b"1"})
    real = folder if target == "folder" else folder / "a.txt"
    link = tmp_path / "link"
    try:
        link.symlink_to(real, target_is_directory=target == "folder")
    except OSError:
        pytest.skip("symlinks are not allowed on this machine")
    with pytest.raises(DomainError) as err:
        hash_artifact(link)
    assert err.value.code == "artifact_unsafe"


def test_hash_given_a_junction_as_the_artifact_raises(tmp_path: Path) -> None:
    if os.name != "nt":
        pytest.skip("junctions exist only on Windows")
    outside = make_folder(tmp_path / "outside", {"secret.txt": b"1234567"})
    done = subprocess.run(
        ["cmd", "/c", "mklink", "/J", str(tmp_path / "jn"), str(outside)],
        capture_output=True,
    )
    if done.returncode != 0:
        pytest.skip("junctions are not allowed on this machine")
    with pytest.raises(DomainError) as err:
        hash_artifact(tmp_path / "jn")
    assert err.value.code == "artifact_unsafe"


def test_hash_given_a_special_file_raises() -> None:
    with pytest.raises(DomainError) as err:
        hash_artifact(Path(os.devnull))  # a character device, not a regular file
    assert err.value.code == "artifact_unsafe"
