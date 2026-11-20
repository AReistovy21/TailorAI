"""The manifest of a custom engine: untrusted JSON in an untrusted folder."""

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

from app.lab.engines.capabilities import EngineCapabilities
from app.lab.engines.snapshots import InvalidDeclarationError, parse_declaration

MANIFEST_FILE = "engine_manifest.json"
MAX_MANIFEST_BYTES = 64 * 1024
# shortcut: hashing runs inside the request, so the entry file is capped;
# upgrade to a job (P1.3) when engines are bigger than this.
MAX_ENTRY_BYTES = 256 * 1024 * 1024
_NAME = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
_FIELDS = {"name", "version", "entry", "capabilities"}
_HASH_CHUNK = 1024 * 1024


class InvalidManifestError(ValueError):
    """The manifest is malformed; the message names the field, never the value."""


class ManifestNotFoundError(Exception):
    """The folder has no engine_manifest.json."""


class UnsafeEntryError(Exception):
    """The entry file is missing or is not inside the folder."""


@dataclass(frozen=True)
class CustomEngineManifest:
    name: str
    version: str
    entry: str
    capabilities: EngineCapabilities
    declaration: dict[str, object]  # the validated `capabilities` JSON, as written


def _text(raw: dict[str, object], field: str, limit: int) -> str:
    value = raw[field]
    if not isinstance(value, str) or not 0 < len(value) <= limit:
        raise InvalidManifestError(f"{field} must be a non-empty string")
    return value


def parse_manifest(raw: object) -> CustomEngineManifest:
    """The only door from untrusted JSON to a manifest."""
    if not isinstance(raw, dict):
        raise InvalidManifestError("manifest must be an object")
    if set(raw) - _FIELDS:
        raise InvalidManifestError("manifest has an unknown field")
    if missing := _FIELDS - set(raw):
        raise InvalidManifestError(f"missing field: {sorted(missing)[0]}")
    name = _text(raw, "name", 64)
    if not _NAME.fullmatch(name):
        raise InvalidManifestError("name must be lower-case letters, digits, . _ -")
    declaration = raw["capabilities"]
    try:
        capabilities = parse_declaration(declaration)
    except InvalidDeclarationError as error:
        # The message may repeat a key of the untrusted file: say it in fixed words.
        reason = (
            "has an unknown field" if str(error).startswith("unknown field") else error
        )
        raise InvalidManifestError(f"capabilities {reason}") from None
    assert isinstance(declaration, dict)  # parse_declaration accepted it
    return CustomEngineManifest(
        name,
        _text(raw, "version", 50),
        _text(raw, "entry", 300),
        capabilities,
        declaration,
    )


def read_manifest(directory: Path) -> tuple[CustomEngineManifest, str]:
    """The manifest of `directory` and the SHA-256 of its entry file."""
    path = directory / MANIFEST_FILE
    if not path.is_file():
        raise ManifestNotFoundError
    try:
        with path.open("rb") as stream:
            data = stream.read(MAX_MANIFEST_BYTES + 1)  # bounded even if it grows
        if len(data) > MAX_MANIFEST_BYTES:
            raise InvalidManifestError("manifest is too large")
        raw = json.loads(data.decode("utf-8"))
    except (OSError, ValueError):
        raise InvalidManifestError("manifest is not valid JSON") from None
    manifest = parse_manifest(raw)
    return manifest, _hash_entry(directory, manifest.entry)


def _hash_entry(directory: Path, entry: str) -> str:
    root = directory.resolve()
    target = (root / entry).resolve()  # resolves `..` and symlinks before the check
    if Path(entry).is_absolute() or not target.is_relative_to(root):
        raise UnsafeEntryError
    if not target.is_file():
        raise UnsafeEntryError
    if target.stat().st_size > MAX_ENTRY_BYTES:
        raise InvalidManifestError("entry file is too large")
    digest = hashlib.sha256()
    with target.open("rb") as stream:
        while chunk := stream.read(_HASH_CHUNK):
            digest.update(chunk)
    return digest.hexdigest()
