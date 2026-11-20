"""Register a custom engine from a folder on this machine."""

import logging
from datetime import UTC, datetime
from pathlib import Path

from app.core.errors import ConflictError, NotFoundError, UnprocessableError
from app.lab.engines.capabilities import EngineSpec
from app.lab.engines.custom.manifest import (
    InvalidManifestError,
    ManifestNotFoundError,
    UnsafeEntryError,
    parse_manifest,
    read_manifest,
)
from app.lab.engines.custom.store import CustomEngineRecord, CustomEngineStore
from app.lab.engines.registry import EngineRegistry
from app.lab.engines.snapshots import SnapshotStore

logger = logging.getLogger(__name__)


def register_custom_engine(
    registry: EngineRegistry,
    store: CustomEngineStore,
    snapshots: SnapshotStore,
    directory: Path,
) -> EngineSpec:
    try:
        manifest, entry_sha256 = read_manifest(directory)
    except ManifestNotFoundError:
        raise NotFoundError(
            "manifest_not_found", "The folder has no engine_manifest.json."
        ) from None
    except InvalidManifestError as error:
        raise UnprocessableError("invalid_manifest", str(error)) from None
    except UnsafeEntryError:
        raise UnprocessableError(
            "unsafe_entry", "The entry file is missing or outside the folder."
        ) from None
    # One name, one engine: a factory is looked up by name, so a custom engine
    # must never share the name of a built-in one.
    if any(spec.name == manifest.name for spec in registry.specs()):
        raise ConflictError("engine_name_taken", "An engine with this name exists.")
    snapshots.record(
        manifest.name, manifest.version, manifest.declaration, datetime.now(UTC)
    )
    store.add(
        CustomEngineRecord(
            manifest.name,
            manifest.version,
            str(directory.resolve()),
            manifest.entry,
            entry_sha256,
            manifest.declaration,
        )
    )
    spec = EngineSpec(manifest.name, manifest.version, manifest.capabilities)
    registry.register(spec)
    return spec


def load_custom_engines(registry: EngineRegistry, store: CustomEngineStore) -> None:
    """Declare the stored engines again after a restart; a broken record is skipped."""
    for record in store.all():
        try:
            capabilities = parse_manifest(
                {
                    "name": record.name,
                    "version": record.version,
                    "entry": record.entry,
                    "capabilities": record.declaration,
                }
            ).capabilities
            registry.register(EngineSpec(record.name, record.version, capabilities))
        except ValueError:
            logger.warning("custom engine %s skipped", record.name, exc_info=True)
