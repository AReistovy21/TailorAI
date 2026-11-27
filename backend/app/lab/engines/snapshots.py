"""Capability snapshots: validated engine declarations kept as dated history."""

import hashlib
import json
import os
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from app.lab.engines.capabilities import (
    DEFAULT_MEMORY_OVERHEAD_BYTES,
    EngineCapabilities,
)

_REQUIRED = {
    "weightFormats",
    "kvCacheTypes",
    "maxTokenProbabilities",
    "supportsToolCalls",
}
_OPTIONAL = {"minGpuArch", "memoryOverheadBytes", "cudaGraphs"}
_FILE_NAME = "engine_snapshots.json"


class InvalidDeclarationError(ValueError):
    """A declaration is malformed; the message names the field, never the value."""


class SnapshotStoreError(Exception):
    """The snapshot file cannot be read or written."""


@dataclass(frozen=True)
class CapabilitySnapshot:
    engine: str
    version: str
    capabilities: EngineCapabilities
    detected_at: datetime
    sha256: str


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _string_list(raw: dict[str, object], field: str) -> frozenset[str]:
    value = raw[field]
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise InvalidDeclarationError(f"{field} must be a list of strings")
    return frozenset(value)


def _arch(value: object) -> dict[str, tuple[int, int]]:
    if not isinstance(value, dict):
        raise InvalidDeclarationError("minGpuArch must be an object")
    result: dict[str, tuple[int, int]] = {}
    for fmt, pair in value.items():
        if not (
            isinstance(pair, list) and len(pair) == 2 and all(_is_int(p) for p in pair)
        ):
            raise InvalidDeclarationError("minGpuArch values must be [major, minor]")
        result[str(fmt)] = (pair[0], pair[1])
    return result


def parse_declaration(raw: object) -> EngineCapabilities:
    """The only door from untrusted JSON to EngineCapabilities."""
    if not isinstance(raw, dict):
        raise InvalidDeclarationError("declaration must be an object")
    if unknown := set(raw) - _REQUIRED - _OPTIONAL:
        raise InvalidDeclarationError(f"unknown field: {sorted(unknown)[0]}")
    if missing := _REQUIRED - set(raw):
        raise InvalidDeclarationError(f"missing field: {sorted(missing)[0]}")
    weights = _string_list(raw, "weightFormats")
    kv_types = _string_list(raw, "kvCacheTypes")
    max_probs = raw["maxTokenProbabilities"]
    if not _is_int(max_probs) or max_probs < 0:
        raise InvalidDeclarationError("maxTokenProbabilities must be an int >= 0")
    tools = raw["supportsToolCalls"]
    if not isinstance(tools, bool):
        raise InvalidDeclarationError("supportsToolCalls must be a bool")
    overhead = raw.get("memoryOverheadBytes", DEFAULT_MEMORY_OVERHEAD_BYTES)
    if not _is_int(overhead) or overhead < 0:
        raise InvalidDeclarationError("memoryOverheadBytes must be an int >= 0")
    graphs = raw.get("cudaGraphs", False)
    if not isinstance(graphs, bool):
        raise InvalidDeclarationError("cudaGraphs must be a bool")
    try:
        return EngineCapabilities(
            weight_formats=weights,
            kv_cache_types=kv_types,
            min_gpu_arch=_arch(raw.get("minGpuArch", {})),
            max_token_probabilities=max_probs,
            supports_tool_calls=tools,
            memory_overhead_bytes=overhead,
            cuda_graphs=graphs,
        )
    except ValueError as error:
        if isinstance(error, InvalidDeclarationError):
            raise
        raise InvalidDeclarationError("minGpuArch names undeclared formats") from error


def _canonical(c: EngineCapabilities) -> dict[str, object]:
    body: dict[str, object] = {
        "weightFormats": sorted(c.weight_formats),
        "kvCacheTypes": sorted(c.kv_cache_types),
        "minGpuArch": {k: list(v) for k, v in c.min_gpu_arch.items()},
        "maxTokenProbabilities": c.max_token_probabilities,
        "supportsToolCalls": c.supports_tool_calls,
        "memoryOverheadBytes": c.memory_overhead_bytes,
    }
    if c.cuda_graphs:  # only when true, so digests of older snapshots stay valid
        body["cudaGraphs"] = True
    return body


def capabilities_hash(c: EngineCapabilities) -> str:
    text = json.dumps(_canonical(c), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class SnapshotStore:
    # shortcut: whole file rewritten on each record;
    # upgrade to a Lab table in P2 when snapshots grow
    def __init__(self, data_dir: Path) -> None:
        self._path = data_dir / _FILE_NAME

    def record(
        self, engine: str, version: str, raw: object, now: datetime
    ) -> CapabilitySnapshot:
        capabilities = parse_declaration(raw)
        existing = self._load()
        snapshot = CapabilitySnapshot(
            engine, version, capabilities, now, capabilities_hash(capabilities)
        )
        self._write([*existing, snapshot])
        return snapshot

    def history(self, engine: str, version: str) -> list[CapabilitySnapshot]:
        return [s for s in self._load() if (s.engine, s.version) == (engine, version)]

    def latest(self, engine: str, version: str) -> CapabilitySnapshot | None:
        found = self.history(engine, version)
        return found[-1] if found else None

    def _load(self) -> list[CapabilitySnapshot]:
        if not self._path.exists():
            return []
        try:
            items = json.loads(self._path.read_text(encoding="utf-8"))["snapshots"]
            return [
                CapabilitySnapshot(
                    i["engine"],
                    i["version"],
                    parse_declaration(i["capabilities"]),
                    datetime.fromisoformat(i["detectedAt"]),
                    i["sha256"],
                )
                for i in items
            ]
        except (OSError, ValueError, KeyError, TypeError) as error:
            raise SnapshotStoreError("snapshot file is unreadable") from error

    def _write(self, snapshots: list[CapabilitySnapshot]) -> None:
        body = {
            "snapshots": [
                {
                    "engine": s.engine,
                    "version": s.version,
                    "detectedAt": s.detected_at.isoformat(),
                    "sha256": s.sha256,
                    "capabilities": _canonical(s.capabilities),
                }
                for s in snapshots
            ]
        }
        tmp_name = ""
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                "w",
                encoding="utf-8",
                dir=self._path.parent,
                delete=False,
                suffix=".tmp",
            ) as tmp:
                tmp_name = tmp.name
                json.dump(body, tmp)
            os.replace(tmp_name, self._path)
        except OSError as error:
            if tmp_name:
                Path(tmp_name).unlink(missing_ok=True)
            raise SnapshotStoreError("snapshot file cannot be written") from error
