"""Making an engine runnable: chmod, Gatekeeper quarantine, Mark of the Web."""

from pathlib import Path

import pytest

from app.lab.engines.manager.errors import NotExecutableError
from app.lab.engines.manager.permissions import ensure_executable_permissions
from app.lab.engines.manager.tests.engine_manager_fakes import FakeHost


def _engine(tmp_path: Path, exe: str = "bin/srv") -> Path:
    for name in (exe, "lib/libggml.so", "lib/libx.dylib", "lib/readme.txt"):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"x")
    return tmp_path / exe


def test_ensure_given_linux_sets_755_on_the_executable_and_the_libraries(
    tmp_path: Path,
) -> None:
    fake = FakeHost("linux")
    exe = _engine(tmp_path)

    ensure_executable_permissions(tmp_path, exe, fake.host)

    assert sorted(fake.chmods) == [
        ("libggml.so", 0o755),
        ("libx.dylib", 0o755),
        ("srv", 0o755),
    ]
    assert fake.runner.calls == []  # no quarantine attribute on linux


def test_ensure_given_macos_also_removes_the_quarantine_attribute(
    tmp_path: Path,
) -> None:
    fake = FakeHost("macos", "arm64")
    exe = _engine(tmp_path)

    ensure_executable_permissions(tmp_path, exe, fake.host)

    assert fake.runner.calls == [
        ["xattr", "-dr", "com.apple.quarantine", str(tmp_path)]
    ]
    assert ("srv", 0o755) in fake.chmods


def test_ensure_given_windows_removes_the_mark_of_the_web_and_does_not_chmod(
    tmp_path: Path,
) -> None:
    fake = FakeHost("windows")
    exe = _engine(tmp_path, "bin/srv.exe")
    (tmp_path / "lib" / "ggml.dll").write_bytes(b"x")

    ensure_executable_permissions(tmp_path, exe, fake.host)

    assert fake.chmods == []
    assert "srv.exe" in fake.ads_removed
    assert "ggml.dll" in fake.ads_removed


def test_ensure_given_windows_and_a_non_executable_extension_raises(
    tmp_path: Path,
) -> None:
    exe = _engine(tmp_path, "bin/srv.txt")

    with pytest.raises(NotExecutableError):
        ensure_executable_permissions(tmp_path, exe, FakeHost("windows").host)


def test_ensure_given_a_missing_executable_raises(tmp_path: Path) -> None:
    with pytest.raises(NotExecutableError):
        ensure_executable_permissions(
            tmp_path, tmp_path / "none", FakeHost("linux").host
        )


def test_ensure_given_non_recursive_only_touches_the_folder_of_the_executable(
    tmp_path: Path,
) -> None:
    fake = FakeHost("macos", "arm64")
    exe = _engine(tmp_path)
    (tmp_path / "bin" / "libside.so").write_bytes(b"x")

    ensure_executable_permissions(tmp_path / "bin", exe, fake.host, recursive=False)

    assert ("libggml.so", 0o755) not in fake.chmods  # lives in lib/, not bin/
    assert ("libside.so", 0o755) in fake.chmods
    assert sorted(fake.runner.calls) == sorted(
        [
            ["xattr", "-d", "com.apple.quarantine", str(exe)],
            [
                "xattr",
                "-d",
                "com.apple.quarantine",
                str(tmp_path / "bin" / "libside.so"),
            ],
        ]
    )
