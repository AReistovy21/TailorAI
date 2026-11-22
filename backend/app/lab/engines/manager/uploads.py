"""Import a local engine from files the browser uploads (the user's own machine)."""

import re
import shutil
from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

from werkzeug.utils import secure_filename

from app.core.errors import UnprocessableError
from app.lab.engines.manager.domain import InstalledEngine
from app.lab.engines.manager.errors import EngineAlreadyInstalledError
from app.lab.engines.manager.manager import EngineManager
from app.lab.engines.manager.schemas import LocalEngineUpload

MAX_UPLOAD_BYTES = 2 * 1024**3
_MAX_SLUG = 56


class UploadedFile(Protocol):
    """What this module needs of an uploaded file (Werkzeug's `FileStorage`)."""

    filename: str | None

    def save(self, dst: Path) -> None: ...


class InvalidUploadError(UnprocessableError):
    def __init__(self, message: str) -> None:
        super().__init__("invalid_upload", message)


def _save_files(folder: Path, files: dict[str, UploadedFile], executable: str) -> Path:
    try:
        folder.mkdir(parents=True)
    except FileExistsError:
        raise EngineAlreadyInstalledError from None
    try:
        for name, uploaded in files.items():
            uploaded.save(folder / name)
        entry = folder / executable
        entry.chmod(0o755)  # our own copy of the file: the user's original is untouched
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    return entry


def upload_local_engine(
    manager: EngineManager,
    local_dir: Path,
    data: LocalEngineUpload,
    uploads: Sequence[UploadedFile],
) -> InstalledEngine:
    """Save the files in `local_dir/<name>/` and register the executable among them.

    File names are reduced to a plain name (no folders), so nothing lands outside
    the engine's own folder. A rejected registration removes what was saved.
    """
    files = {secure_filename(u.filename or ""): u for u in uploads if u.filename}
    files.pop("", None)
    executable = secure_filename(data.executable)
    slug = re.sub(r"[^a-z0-9]+", "-", data.name.lower()).strip("-")[:_MAX_SLUG]
    if not files or executable not in files or not slug:
        raise InvalidUploadError("Upload the executable and give the engine a name.")
    entry = _save_files(local_dir / slug, files, executable)
    try:
        return manager.import_local_engine(
            str(entry),
            data.name,
            data.supported_formats,
            data.preset_type,
            data.custom_args,
        )
    except BaseException:
        shutil.rmtree(entry.parent, ignore_errors=True)
        raise
