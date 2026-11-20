"""P1.11: the manifest of a custom engine (untrusted JSON and an untrusted folder)."""

import hashlib
import json
from pathlib import Path

import pytest

from app.lab.engines.custom.manifest import (
    InvalidManifestError,
    ManifestNotFoundError,
    UnsafeEntryError,
    parse_manifest,
    read_manifest,
)

CAPS = {
    "weightFormats": ["Q4_K_M"],
    "kvCacheTypes": ["f16"],
    "maxTokenProbabilities": 128,
    "supportsToolCalls": True,
    "memoryOverheadBytes": 500_000_000,
}


def _manifest(**changes: object) -> dict[str, object]:
    return {
        "name": "my-engine",
        "version": "1.0.0",
        "entry": "bin/run.sh",
        "capabilities": CAPS,
    } | changes


def test_parse_manifest_given_valid_json_returns_the_manifest() -> None:
    result = parse_manifest(_manifest())

    assert (result.name, result.version, result.entry) == (
        "my-engine",
        "1.0.0",
        "bin/run.sh",
    )
    assert result.capabilities.memory_overhead_bytes == 500_000_000
    assert result.capabilities.max_token_probabilities == 128


@pytest.mark.parametrize(
    "broken",
    [
        "not an object",
        _manifest(name="Bad Name"),
        _manifest(name=""),
        _manifest(version=""),
        _manifest(entry=""),
        _manifest(extra="field"),
        _manifest(capabilities={"weightFormats": []}),
        _manifest(capabilities="x"),
        {"name": "a", "version": "1", "entry": "x"},  # no capabilities
    ],
)
def test_parse_manifest_given_a_malformed_manifest_raises(broken: object) -> None:
    with pytest.raises(InvalidManifestError):
        parse_manifest(broken)


def _folder(tmp_path: Path, manifest: object | None = None) -> Path:
    (tmp_path / "bin").mkdir()
    (tmp_path / "bin" / "run.sh").write_bytes(b"#!/bin/sh\n")
    (tmp_path / "engine_manifest.json").write_text(
        json.dumps(_manifest() if manifest is None else manifest), encoding="utf-8"
    )
    return tmp_path


def test_read_manifest_given_a_folder_returns_the_manifest_and_the_entry_hash(
    tmp_path: Path,
) -> None:
    manifest, entry_sha256 = read_manifest(_folder(tmp_path))

    assert manifest.name == "my-engine"
    assert entry_sha256 == hashlib.sha256(b"#!/bin/sh\n").hexdigest()


def test_read_manifest_given_no_manifest_file_raises(tmp_path: Path) -> None:
    with pytest.raises(ManifestNotFoundError):
        read_manifest(tmp_path)


def test_read_manifest_given_invalid_json_raises_invalid_manifest(
    tmp_path: Path,
) -> None:
    (tmp_path / "engine_manifest.json").write_text("{nope", encoding="utf-8")

    with pytest.raises(InvalidManifestError):
        read_manifest(tmp_path)


def test_read_manifest_given_a_huge_manifest_raises_invalid_manifest(
    tmp_path: Path,
) -> None:
    (tmp_path / "engine_manifest.json").write_text(" " * 70_000, encoding="utf-8")

    with pytest.raises(InvalidManifestError):
        read_manifest(tmp_path)


@pytest.mark.parametrize(
    "entry", ["../outside.sh", "/etc/passwd", "bin/missing.sh", "bin"]
)
def test_read_manifest_given_an_unsafe_or_missing_entry_raises(
    tmp_path: Path, entry: str
) -> None:
    root = tmp_path / "engine"
    root.mkdir()
    (tmp_path / "outside.sh").write_bytes(b"x")
    folder = _folder(root, _manifest(entry=entry))

    with pytest.raises(UnsafeEntryError):
        read_manifest(folder)
