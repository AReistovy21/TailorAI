"""Installing an engine: a fixed sequence (Template Method), four ways to fill it in."""

import hashlib
import hmac
import shutil
import threading
import uuid
from abc import ABC, abstractmethod
from collections.abc import Callable
from pathlib import Path

from app.lab.engines.manager.archive import safe_extract
from app.lab.engines.manager.domain import CatalogEntry, InstalledEngine
from app.lab.engines.manager.downloader import MAX_DOWNLOAD_BYTES, Downloader
from app.lab.engines.manager.errors import (
    ChecksumMismatchError,
    EngineAlreadyInstalledError,
    ExecutableNotFoundError,
    InstallCommandError,
    InvalidLocalEngineError,
    UnsupportedPlatformError,
)
from app.lab.engines.manager.host import Host
from app.lab.engines.manager.permissions import ensure_executable_permissions
from app.lab.engines.manager.store import write_engine_json

type Log = Callable[[str], None]
STAGING = ".staging"
_HASH_CHUNK = 1024 * 1024
_ARCHIVE_SUFFIXES = (".tar.gz", ".tgz", ".zip")


class BaseEngineStrategy(ABC):
    # True when the files cannot be moved after creation (a venv has absolute paths):
    # they are built where they stay and removed again if the install fails.
    IN_PLACE = False

    def __init__(self, engines_dir: Path, host: Host) -> None:
        self.engines_dir = engines_dir
        self.host = host
        self._locks: dict[str, threading.Lock] = {}
        self._locks_guard = threading.Lock()

    def install(self, entry: CatalogEntry, log: Log) -> InstalledEngine:
        """One install per engine id at a time; a second one finds it installed."""
        with self._locks_guard:
            lock = self._locks.setdefault(entry.id, threading.Lock())
        with lock:
            return self._install(entry, log)

    def _install(self, entry: CatalogEntry, log: Log) -> InstalledEngine:
        self.validate_spec(entry)
        final = self.engines_dir / entry.id
        if final.exists():
            raise EngineAlreadyInstalledError
        staging = self.engines_dir / STAGING
        work = final if self.IN_PLACE else staging / uuid.uuid4().hex
        work.mkdir(parents=True)
        try:
            artifact = self.fetch(entry, work, log)
            self.verify_checksum(entry, artifact)
            executable = self.unpack(entry, artifact, work, log)
            self.ensure_executable_permissions(entry, work, executable)
            engine = self.write_engine_manifest(entry, work, final, executable)
            if not self.IN_PLACE:
                work.replace(final)  # published in one step: no half-installed engine
        except BaseException:
            shutil.rmtree(work, ignore_errors=True)
            raise
        finally:
            if not self.IN_PLACE:
                shutil.rmtree(work, ignore_errors=True)
                try:
                    staging.rmdir()
                except OSError:
                    pass  # another install is staging; leave it
        return engine

    @abstractmethod
    def validate_spec(self, entry: CatalogEntry) -> None: ...

    @abstractmethod
    def fetch(self, entry: CatalogEntry, work: Path, log: Log) -> Path | None: ...

    @abstractmethod
    def verify_checksum(self, entry: CatalogEntry, artifact: Path | None) -> None: ...

    @abstractmethod
    def unpack(
        self, entry: CatalogEntry, artifact: Path | None, work: Path, log: Log
    ) -> str:
        """Put the engine in `work` and return its executable path as it will be
        once published (a file path, or the image name for Docker)."""

    @abstractmethod
    def ensure_executable_permissions(
        self, entry: CatalogEntry, work: Path, executable: str
    ) -> None: ...

    def write_engine_manifest(
        self, entry: CatalogEntry, work: Path, final: Path, executable: str
    ) -> InstalledEngine:
        engine = InstalledEngine(
            id=entry.id,
            name=entry.name,
            provider=entry.provider,
            version=entry.version,
            supported_formats=entry.supported_formats,
            executable_path=executable,
            launch_args_template=entry.launch_args_template,
            health_endpoint=entry.health_endpoint,
            api_style=entry.api_style,
        )
        write_engine_json(work, engine)
        return engine

    def _in_work(self, work: Path, final: Path, executable: str) -> Path:
        """Where the executable is now, before the folder is published."""
        path = Path(executable)
        return work / path.relative_to(final) if path.is_relative_to(final) else path


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(_HASH_CHUNK):
            digest.update(chunk)
    return digest.hexdigest()


class GitHubReleaseStrategy(BaseEngineStrategy):
    def __init__(self, engines_dir: Path, host: Host, downloader: Downloader) -> None:
        super().__init__(engines_dir, host)
        self.downloader = downloader

    def validate_spec(self, entry: CatalogEntry) -> None:
        if self.host.platform_key not in entry.assets:
            raise UnsupportedPlatformError

    def fetch(self, entry: CatalogEntry, work: Path, log: Log) -> Path | None:
        asset = entry.assets[self.host.platform_key]
        suffix = next((s for s in _ARCHIVE_SUFFIXES if asset.url.endswith(s)), "")
        artifact = work / f"download{suffix}"
        log(f"Downloading {entry.name} {entry.version}")
        self.downloader.fetch(asset.url, artifact, MAX_DOWNLOAD_BYTES)
        return artifact

    def verify_checksum(self, entry: CatalogEntry, artifact: Path | None) -> None:
        assert artifact is not None
        expected = entry.assets[self.host.platform_key].sha256
        if not hmac.compare_digest(_sha256(artifact), expected):
            raise ChecksumMismatchError

    def unpack(
        self, entry: CatalogEntry, artifact: Path | None, work: Path, log: Log
    ) -> str:
        assert artifact is not None
        log("Unpacking")
        safe_extract(artifact, work)
        artifact.unlink()
        relative = entry.assets[self.host.platform_key].executable
        target = (work / relative).resolve()
        if not target.is_relative_to(work.resolve()) or not target.is_file():
            raise ExecutableNotFoundError
        return str(self.engines_dir / entry.id / relative)

    def ensure_executable_permissions(
        self, entry: CatalogEntry, work: Path, executable: str
    ) -> None:
        final = self.engines_dir / entry.id
        ensure_executable_permissions(
            work, self._in_work(work, final, executable), self.host
        )


class UvVenvStrategy(BaseEngineStrategy):
    IN_PLACE = True

    def _bin(self, work: Path) -> Path:
        return work / "venv" / ("Scripts" if self.host.system == "windows" else "bin")

    def validate_spec(self, entry: CatalogEntry) -> None:
        if not entry.packages or not entry.executable:
            raise InstallCommandError

    def fetch(self, entry: CatalogEntry, work: Path, log: Log) -> Path | None:
        log("Creating the virtual environment")
        if self.host.run(["uv", "venv", str(work / "venv")]).returncode != 0:
            raise InstallCommandError
        return None

    def verify_checksum(self, entry: CatalogEntry, artifact: Path | None) -> None:
        return  # the packages are pinned by version; uv checks them against the index

    def unpack(
        self, entry: CatalogEntry, artifact: Path | None, work: Path, log: Log
    ) -> str:
        suffix = ".exe" if self.host.system == "windows" else ""
        python = self._bin(work) / f"python{suffix}"
        log("Installing " + ", ".join(entry.packages))
        install = ["uv", "pip", "install", "--python", str(python), *entry.packages]
        if self.host.run(install).returncode != 0:
            raise InstallCommandError
        script = self._bin(work) / f"{entry.executable}{suffix}"
        if not script.is_file():
            raise ExecutableNotFoundError
        return str(script)

    def ensure_executable_permissions(
        self, entry: CatalogEntry, work: Path, executable: str
    ) -> None:
        script = Path(executable)
        ensure_executable_permissions(script.parent, script, self.host, recursive=False)


class DockerStrategy(BaseEngineStrategy):
    def validate_spec(self, entry: CatalogEntry) -> None:
        if not entry.image:
            raise InstallCommandError

    def fetch(self, entry: CatalogEntry, work: Path, log: Log) -> Path | None:
        log(f"Pulling {entry.image}")
        assert entry.image is not None
        if self.host.run(["docker", "pull", entry.image]).returncode != 0:
            raise InstallCommandError
        return None

    def verify_checksum(self, entry: CatalogEntry, artifact: Path | None) -> None:
        return  # docker verifies the layers; a digest in the image name pins them

    def unpack(
        self, entry: CatalogEntry, artifact: Path | None, work: Path, log: Log
    ) -> str:
        assert entry.image is not None
        return entry.image

    def ensure_executable_permissions(
        self, entry: CatalogEntry, work: Path, executable: str
    ) -> None:
        return  # nothing on this machine is executed directly


class LocalBinaryStrategy(BaseEngineStrategy):
    """A binary or script the user keeps on disk: registered in place, never copied."""

    def validate_spec(self, entry: CatalogEntry) -> None:
        path = Path(entry.executable or "")
        if not path.is_absolute() or not path.is_file():
            raise InvalidLocalEngineError("The file must be an existing absolute path.")

    def fetch(self, entry: CatalogEntry, work: Path, log: Log) -> Path | None:
        return None

    def verify_checksum(self, entry: CatalogEntry, artifact: Path | None) -> None:
        return  # the user's own file: there is no reference checksum

    def unpack(
        self, entry: CatalogEntry, artifact: Path | None, work: Path, log: Log
    ) -> str:
        return str(entry.executable)

    def ensure_executable_permissions(
        self, entry: CatalogEntry, work: Path, executable: str
    ) -> None:
        binary = Path(executable)
        try:
            ensure_executable_permissions(
                binary.parent, binary, self.host, recursive=False
            )
        except Exception:  # noqa: BLE001  # e.g. a Windows file that cannot be run
            raise InvalidLocalEngineError("This file cannot be run here.") from None
