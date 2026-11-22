"""Unpacking a downloaded engine: nothing may land outside the target."""

import io
import tarfile
import zipfile
from pathlib import Path

import pytest

from app.lab.engines.manager.archive import safe_extract
from app.lab.engines.manager.errors import UnsafeArchiveError
from app.lab.engines.manager.tests.engine_manager_fakes import tar_gz_bytes, zip_bytes


def _write(tmp_path: Path, name: str, data: bytes) -> Path:
    path = tmp_path / name
    path.write_bytes(data)
    return path


def test_safe_extract_given_a_zip_extracts_the_files(tmp_path: Path) -> None:
    archive = _write(
        tmp_path, "e.zip", zip_bytes({"bin/srv": b"abc", "lib/a.so": b"x"})
    )
    target = tmp_path / "out"

    safe_extract(archive, target)

    assert (target / "bin" / "srv").read_bytes() == b"abc"
    assert (target / "lib" / "a.so").read_bytes() == b"x"


def test_safe_extract_given_a_tar_gz_extracts_the_files(tmp_path: Path) -> None:
    archive = _write(tmp_path, "e.tar.gz", tar_gz_bytes({"bin/srv": b"abc"}))
    target = tmp_path / "out"

    safe_extract(archive, target)

    assert (target / "bin" / "srv").read_bytes() == b"abc"


@pytest.mark.parametrize(
    "name",
    [
        "../evil.txt",
        "a/../../evil.txt",
        "/abs/evil.txt",
        "C:/evil.txt",
        "a:b/evil.txt",
        "C:\\evil.txt",
    ],
)
def test_safe_extract_given_a_zip_slip_member_raises_and_writes_nothing_outside(
    tmp_path: Path, name: str
) -> None:
    archive = _write(tmp_path, "e.zip", zip_bytes({"ok.txt": b"1", name: b"evil"}))
    target = tmp_path / "out"

    with pytest.raises(UnsafeArchiveError):
        safe_extract(archive, target)

    assert not (tmp_path / "evil.txt").exists()
    assert not Path("/abs/evil.txt").exists()


def test_safe_extract_given_a_tar_slip_member_raises(tmp_path: Path) -> None:
    archive = _write(tmp_path, "e.tar.gz", tar_gz_bytes({"../evil.txt": b"evil"}))

    with pytest.raises(UnsafeArchiveError):
        safe_extract(archive, tmp_path / "out")

    assert not (tmp_path / "evil.txt").exists()


@pytest.mark.parametrize("kind", [tarfile.SYMTYPE, tarfile.LNKTYPE])
def test_safe_extract_given_a_link_member_raises(tmp_path: Path, kind: bytes) -> None:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
        info = tarfile.TarInfo("link")
        info.type = kind
        info.linkname = "/etc/passwd"
        archive.addfile(info)
    path = _write(tmp_path, "e.tar.gz", buffer.getvalue())

    with pytest.raises(UnsafeArchiveError):
        safe_extract(path, tmp_path / "out")


def test_safe_extract_given_a_zip_symlink_member_raises(tmp_path: Path) -> None:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        info = zipfile.ZipInfo("link")
        info.external_attr = 0o120777 << 16  # a symlink in the unix mode bits
        archive.writestr(info, "/etc/passwd")
    path = _write(tmp_path, "e.zip", buffer.getvalue())

    with pytest.raises(UnsafeArchiveError):
        safe_extract(path, tmp_path / "out")


def test_safe_extract_given_more_bytes_than_allowed_raises(tmp_path: Path) -> None:
    archive = _write(tmp_path, "e.zip", zip_bytes({"big": b"x" * 100}))

    with pytest.raises(UnsafeArchiveError):
        safe_extract(archive, tmp_path / "out", max_bytes=50)


def test_safe_extract_given_too_many_files_raises(tmp_path: Path) -> None:
    archive = _write(tmp_path, "e.zip", zip_bytes({f"f{i}": b"x" for i in range(5)}))

    with pytest.raises(UnsafeArchiveError):
        safe_extract(archive, tmp_path / "out", max_files=3)


def test_safe_extract_given_an_unknown_format_raises(tmp_path: Path) -> None:
    archive = _write(tmp_path, "e.rar", b"nope")

    with pytest.raises(UnsafeArchiveError):
        safe_extract(archive, tmp_path / "out")
