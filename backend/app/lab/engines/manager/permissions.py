"""Make an engine runnable on this operating system."""

from pathlib import Path

from app.lab.engines.manager.errors import NotExecutableError
from app.lab.engines.manager.host import Host

WINDOWS_EXECUTABLE = {".exe", ".bat", ".cmd", ".com"}
LIBRARY_SUFFIXES = (".so", ".dylib", ".dll")
QUARANTINE = "com.apple.quarantine"


def _is_library(path: Path) -> bool:
    return path.suffix in LIBRARY_SUFFIXES or ".so." in path.name


def _files(root: Path, recursive: bool) -> list[Path]:
    found = root.rglob("*") if recursive else root.iterdir()
    return sorted(p for p in found if p.is_file())


def ensure_executable_permissions(
    root: Path, executable: Path, host: Host, *, recursive: bool = True
) -> None:
    """chmod 755 (Linux, macOS), clear Gatekeeper quarantine (macOS) or the Mark of
    the Web (Windows) on the executable and its libraries.

    `recursive` is False for a binary the user keeps in a folder of their own: only
    the files next to it are touched, never the whole tree.
    """
    if not executable.is_file():
        raise NotExecutableError
    if host.system == "windows" and executable.suffix.lower() not in WINDOWS_EXECUTABLE:
        raise NotExecutableError
    targets = [executable, *(p for p in _files(root, recursive) if _is_library(p))]
    if host.system == "windows":
        for path in targets:
            host.remove_ads(path)
        return
    for path in targets:
        host.chmod(path, 0o755)
    if host.system == "macos":
        if recursive:
            host.run(["xattr", "-dr", QUARANTINE, str(root)])
        else:
            for path in targets:
                host.run(["xattr", "-d", QUARANTINE, str(path)])
