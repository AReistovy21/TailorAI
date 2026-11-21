"""The catalog of engines the app may download: strict, in the repository."""

import json
import re
from collections.abc import Mapping
from pathlib import Path

from app.lab.engines.manager.domain import (
    API_STYLES,
    Asset,
    CatalogEntry,
    Provider,
)
from app.lab.engines.manager.errors import (
    InvalidCatalogError,
    InvalidLaunchTemplateError,
)
from app.lab.engines.manager.runtime import validate_template

CATALOG_FILE = Path(__file__).with_name("engines_catalog.json")
_ID = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_GITHUB_URL = re.compile(
    r"^https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/releases/download/\S+$"
)
_PINNED = re.compile(r"^[A-Za-z0-9._-]+==[A-Za-z0-9.+!_-]+$")
_SCRIPT = re.compile(r"^[A-Za-z0-9._-]+$")
_IMAGE = re.compile(
    r"^[a-z0-9][a-z0-9./_-]*(:[A-Za-z0-9._-]+)?(@sha256:[0-9a-f]{64})?$"
)
_FIELDS = {
    "id",
    "name",
    "provider",
    "version",
    "supportedFormats",
    "launchArgsTemplate",
    "healthEndpoint",
    "apiStyle",
    "assets",
    "packages",
    "executable",
    "image",
}


def _text(
    raw: Mapping[str, object], field: str, pattern: re.Pattern[str] | None = None
) -> str:
    value = raw.get(field)
    if not isinstance(value, str) or not value or len(value) > 300:
        raise InvalidCatalogError(f"{field} must be a non-empty string")
    if pattern and not pattern.fullmatch(value):
        raise InvalidCatalogError(f"{field} has an invalid value")
    return value


def _strings(
    raw: Mapping[str, object], field: str, *, required: bool = True
) -> tuple[str, ...]:
    value = raw.get(field, [])
    if not isinstance(value, list) or not all(isinstance(v, str) and v for v in value):
        raise InvalidCatalogError(f"{field} must be a list of strings")
    if required and not value:
        raise InvalidCatalogError(f"{field} cannot be empty")
    return tuple(value)


def _template(raw: Mapping[str, object]) -> tuple[str, ...]:
    template = _strings(raw, "launchArgsTemplate")
    try:
        validate_template(template)
    except InvalidLaunchTemplateError:
        raise InvalidCatalogError(
            "launchArgsTemplate has an unknown placeholder or a non-loopback host"
        ) from None
    return template


def _assets(raw: Mapping[str, object]) -> dict[str, Asset]:
    value = raw.get("assets")
    if not isinstance(value, dict) or not value:
        raise InvalidCatalogError("assets must name at least one platform")
    assets: dict[str, Asset] = {}
    for platform_key, item in value.items():
        if not isinstance(item, dict):
            raise InvalidCatalogError("an asset must be an object")
        executable = _text(item, "executable")
        parts = Path(executable).parts
        if Path(executable).is_absolute() or ".." in parts or "\\" in executable:
            raise InvalidCatalogError("asset executable must be a relative path")
        assets[str(platform_key)] = Asset(
            _text(item, "url", _GITHUB_URL), _text(item, "sha256", _SHA256), executable
        )
    return assets


def _entry(raw: object) -> CatalogEntry:
    if not isinstance(raw, dict):
        raise InvalidCatalogError("an engine must be an object")
    if set(raw) - _FIELDS:
        raise InvalidCatalogError("an engine has an unknown field")
    try:
        provider = Provider(_text(raw, "provider"))
    except ValueError:
        raise InvalidCatalogError("provider is not valid") from None
    if provider is Provider.LOCAL:
        raise InvalidCatalogError("a catalog cannot hold local engines")
    api_style = _text(raw, "apiStyle")
    if api_style not in API_STYLES:
        raise InvalidCatalogError("apiStyle is not valid")
    health = _text(raw, "healthEndpoint")
    if not health.startswith("/"):
        raise InvalidCatalogError("healthEndpoint must start with /")
    common = {
        "id": _text(raw, "id", _ID),
        "name": _text(raw, "name"),
        "provider": provider,
        "version": _text(raw, "version"),
        "supported_formats": _strings(raw, "supportedFormats"),
        "launch_args_template": _template(raw),
        "health_endpoint": health,
        "api_style": api_style,
    }
    if provider is Provider.GITHUB:
        return CatalogEntry(**common, assets=_assets(raw))  # type: ignore[arg-type]
    if provider is Provider.UV:
        packages = _strings(raw, "packages")
        if not all(_PINNED.fullmatch(p) for p in packages):
            raise InvalidCatalogError("packages must be pinned name==version")
        return CatalogEntry(
            **common,  # type: ignore[arg-type]
            packages=packages,
            executable=_text(raw, "executable", _SCRIPT),
        )
    return CatalogEntry(**common, image=_text(raw, "image", _IMAGE))  # type: ignore[arg-type]


def parse_catalog(raw: object) -> dict[str, CatalogEntry]:
    """The only door from the catalog JSON to entries."""
    if not isinstance(raw, dict) or raw.get("version") != 1:
        raise InvalidCatalogError("catalog must be an object of version 1")
    engines = raw.get("engines")
    if not isinstance(engines, list):
        raise InvalidCatalogError("engines must be a list")
    result: dict[str, CatalogEntry] = {}
    for item in engines:
        entry = _entry(item)
        if entry.id in result:
            raise InvalidCatalogError("duplicate engine id")
        result[entry.id] = entry
    return result


def load_catalog(path: Path = CATALOG_FILE) -> dict[str, CatalogEntry]:
    return parse_catalog(json.loads(path.read_text(encoding="utf-8")))
