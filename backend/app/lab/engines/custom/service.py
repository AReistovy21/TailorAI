"""Register a custom engine from a folder on this machine."""

import logging
import threading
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
from app.lab.engines.custom.store import (
    CustomEngineRecord,
    CustomEngineStore,
    CustomEngineStoreError,
)
from app.lab.engines.registry import EngineRegistry
from app.lab.engines.snapshots import SnapshotStore

logger = logging.getLogger(__name__)
# One registration at a time: the name check, the store and the registry move together.
_REGISTER_LOCK = threading.Lock()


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
    with _REGISTER_LOCK:
        # One name, one engine: a factory is looked up by name, so a custom engine
        # must never share the name of a built-in one.
        if any(spec.name == manifest.name for spec in registry.specs()):
            raise ConflictError("engine_name_taken", "An engine with this name exists.")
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
        snapshots.record(
            manifest.name, manifest.version, manifest.declaration, datetime.now(UTC)
        )
        spec = EngineSpec(manifest.name, manifest.version, manifest.capabilities)
        registry.register(spec)
    return spec


def load_custom_engines(registry: EngineRegistry, store: CustomEngineStore) -> None:
    """Declare the stored engines again after a restart; a broken record is skipped."""
    try:
        records = store.all()
    except CustomEngineStoreError:
        logger.warning("custom engine file is unreadable; none loaded", exc_info=True)
        return
    for record in records:
        if any(spec.name == record.name for spec in registry.specs()):
            logger.warning("custom engine %s skipped: name taken", record.name)
            continue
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
