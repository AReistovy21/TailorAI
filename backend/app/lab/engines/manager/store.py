"""`engine.json`: the normalized manifest each installed engine keeps in its folder."""

import json
import logging
from pathlib import Path

from app.lab.engines.manager.domain import InstalledEngine, Provider

MANIFEST_NAME = "engine.json"
logger = logging.getLogger(__name__)


def write_engine_json(folder: Path, engine: InstalledEngine) -> None:
    body = {
        "id": engine.id,
        "name": engine.name,
        "provider": engine.provider.value,
        "version": engine.version,
        "supported_formats": list(engine.supported_formats),
        "executable_path": engine.executable_path,
        "launch_args_template": list(engine.launch_args_template),
        "health_endpoint": engine.health_endpoint,
        "api_style": engine.api_style,
    }
    (folder / MANIFEST_NAME).write_text(json.dumps(body, indent=2), encoding="utf-8")


def read_engine_manifest(path: Path) -> InstalledEngine:
    """Read one `engine.json`; ValueError when it is malformed."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return InstalledEngine(
            id=str(raw["id"]),
            name=str(raw["name"]),
            provider=Provider(raw["provider"]),
            version=str(raw["version"]),
            supported_formats=tuple(str(f) for f in raw["supported_formats"]),
            executable_path=str(raw["executable_path"]),
            launch_args_template=tuple(str(a) for a in raw["launch_args_template"]),
            health_endpoint=str(raw["health_endpoint"]),
            api_style=str(raw["api_style"]),
        )
    except (OSError, KeyError, TypeError) as error:
        raise ValueError("engine.json is malformed") from error


def list_installed(engines_dir: Path) -> list[InstalledEngine]:
    """Every installed engine; a folder with a broken manifest is skipped."""
    if not engines_dir.is_dir():
        return []
    found: list[InstalledEngine] = []
    for manifest in sorted(engines_dir.glob(f"*/{MANIFEST_NAME}")):
        try:
            found.append(read_engine_manifest(manifest))
        except ValueError:
            logger.warning("engine manifest skipped: %s", manifest.parent.name)
    return found
