"""Plugins, their write-only secrets and the control files of a project."""

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import (
    ConflictError,
    NotFoundError,
    ServiceUnavailableError,
    UnprocessableError,
)
from app.core.hf_token.crypto import TokenCipher
from app.lab.harness_plugins import control
from app.lab.harness_plugins.models import HarnessPlugin, HarnessPluginSecret
from app.lab.harness_plugins.schemas import (
    ComposedInstructions,
    ControlFile,
    ControlScan,
    FileKind,
    HooksState,
    PluginList,
    PluginRead,
    PresetList,
    PresetRead,
    PresetTool,
)
from app.lab.harness_projects import folders
from app.lab.harness_projects import service as projects
from app.lab.harness_projects.models import HarnessProject
from app.lab.plugins.control_files import (
    CONTROL_FILES_DESCRIPTION,
    CONTROL_FILES_PLUGIN_ID,
    control_files_manifest,
)
from app.lab.plugins.hooks import load_hooks, parse_hooks
from app.lab.plugins.manifest import (
    ManifestTooLargeError,
    PluginManifest,
    parse_manifest,
)
from app.lab.plugins.markdown_files import Scope, hash_files, scan_control
from app.lab.plugins.presets import get_preset, load_presets
from app.lab.plugins.remote_mcp import RemoteSpec

# Plugins that ship with the app; none yet.
BUILTIN: tuple[PluginManifest, ...] = ()
MAX_COMMAND_PARTS = 20
MAX_COMMAND_PART_CHARS = 500
MAX_HOOKS_BYTES = 65_536


def _summary(error: ValidationError) -> str:
    """Where and why, never the input value."""
    return "; ".join(
        f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in error.errors()
    )


def _read(manifest: PluginManifest, secrets_set: list[str], source: str) -> PluginRead:
    return PluginRead(
        plugin_id=manifest.id,
        name=manifest.name,
        version=manifest.version,
        kind=manifest.kind,
        capabilities=list(manifest.capabilities),
        nodes=[n.model_dump(by_alias=True) for n in manifest.nodes],
        permissions=manifest.permissions.model_dump(by_alias=True),
        required_secrets=list(manifest.required_secrets),
        secrets_set=secrets_set,
        source=source,  # type: ignore[arg-type]
    )


def _native_manifest(plugin_id: str) -> PluginManifest | None:
    if plugin_id == CONTROL_FILES_PLUGIN_ID:
        return control_files_manifest()
    preset = get_preset(plugin_id)
    return preset.manifest() if preset is not None else None


def _manifest_of(row: HarnessPlugin) -> PluginManifest:
    stored = PluginManifest.model_validate(row.manifest)
    if stored.kind == "native":
        # the catalog is the source of truth: a preset installed before a
        # catalog update must show (and be configurable for) its new tools
        manifest = _native_manifest(stored.id)
        if manifest is not None:
            return manifest
    return stored


async def _secret_names(
    session: AsyncSession, owner_id: UUID, plugin_id: str | None = None
) -> dict[str, list[str]]:
    query = select(HarnessPluginSecret.plugin_id, HarnessPluginSecret.name).where(
        HarnessPluginSecret.owner_id == owner_id
    )
    if plugin_id is not None:
        query = query.where(HarnessPluginSecret.plugin_id == plugin_id)
    names: dict[str, list[str]] = {}
    for pid, name in await session.execute(query.order_by(HarnessPluginSecret.name)):
        names.setdefault(pid, []).append(name)
    return names


async def list_plugins(session: AsyncSession, owner_id: UUID) -> PluginList:
    rows = await session.scalars(
        select(HarnessPlugin)
        .where(HarnessPlugin.owner_id == owner_id)
        .order_by(HarnessPlugin.plugin_id)
    )
    names = await _secret_names(session, owner_id)
    items = [_read(m, [], "builtin") for m in BUILTIN] + [
        _read(_manifest_of(r), names.get(r.plugin_id, []), "user") for r in rows
    ]
    return PluginList(items=items, total=len(items))


def _check_command(command: object) -> list[str]:
    if (
        not isinstance(command, list)
        or not 1 <= len(command) <= MAX_COMMAND_PARTS
        or not all(
            isinstance(p, str)
            and 1 <= len(p) <= MAX_COMMAND_PART_CHARS
            and "\0" not in p
            for p in command
        )
        # the first part becomes the container's entrypoint: never a runtime flag
        or command[0][0] in "[-"
    ):
        raise UnprocessableError(
            "command_invalid",
            "The command must be a list of 1 to 20 non-empty strings, the first "
            "not starting with '-' or '['.",
        )
    return list(command)


def _check_manifest(raw: dict[str, Any]) -> PluginManifest:
    try:
        manifest = parse_manifest(json.dumps(raw))
    except ManifestTooLargeError as error:
        raise UnprocessableError("manifest_invalid", str(error)) from error
    except ValidationError as error:
        raise UnprocessableError("manifest_invalid", _summary(error)) from error
    if manifest.kind != "mcp":
        raise UnprocessableError("manifest_invalid", "The plugin kind must be mcp.")
    return manifest


async def register_mcp(
    session: AsyncSession,
    owner_id: UUID,
    raw_manifest: dict[str, Any],
    raw_command: object,
) -> PluginRead:
    manifest = _check_manifest(raw_manifest)
    command = _check_command(raw_command)
    if manifest.id in {m.id for m in BUILTIN}:
        raise ConflictError("plugin_exists", "A plugin with this id already exists.")
    session.add(
        HarnessPlugin(
            owner_id=owner_id,
            plugin_id=manifest.id,
            manifest=manifest.model_dump(by_alias=True, mode="json"),
            command=command,
        )
    )
    try:
        await session.commit()
    except IntegrityError as error:
        await session.rollback()
        raise ConflictError(
            "plugin_exists", "A plugin with this id already exists."
        ) from error
    return _read(manifest, [], "user")


async def list_presets(session: AsyncSession, owner_id: UUID) -> PresetList:
    ids = set(
        await session.scalars(
            select(HarnessPlugin.plugin_id).where(HarnessPlugin.owner_id == owner_id)
        )
    )
    items = [
        PresetRead(
            preset_id=p.preset_id,
            group=p.group,
            name=p.name,
            description=p.description,
            capabilities=list(p.capabilities),
            required_secrets=list(p.required_secrets),
            network_hosts=list(p.permissions.network_hosts),
            tools=[
                PresetTool(
                    id=t.id, title=t.title, writes=t.writes, destructive=t.destructive
                )
                for t in p.tools
            ],
            installed=p.preset_id in ids,
        )
        for p in load_presets()
    ]
    cf_manifest = control_files_manifest()
    items.append(
        PresetRead(
            preset_id=cf_manifest.id,
            group="tools",
            name=cf_manifest.name,
            description=CONTROL_FILES_DESCRIPTION,
            capabilities=list(cf_manifest.capabilities),
            required_secrets=list(cf_manifest.required_secrets),
            network_hosts=list(cf_manifest.permissions.network_hosts),
            tools=[
                PresetTool(
                    id=n.id, title=n.title, writes=n.writes, destructive=n.destructive
                )
                for n in cf_manifest.nodes
            ],
            installed=cf_manifest.id in ids,
        )
    )
    return PresetList(items=items, total=len(items))


async def install_preset(
    session: AsyncSession, owner_id: UUID, preset_id: str
) -> PluginRead:
    """Store the preset's manifest as a native plugin; nothing is called."""
    manifest = _native_manifest(preset_id)
    if manifest is None:
        raise NotFoundError("preset_not_found", "Preset not found.")
    session.add(
        HarnessPlugin(
            owner_id=owner_id,
            plugin_id=manifest.id,
            manifest=manifest.model_dump(by_alias=True, mode="json"),
            command=[],
        )
    )
    try:
        await session.commit()
    except IntegrityError as error:
        await session.rollback()
        raise ConflictError(
            "plugin_exists", "A plugin with this id already exists."
        ) from error
    return _read(manifest, [], "user")


async def get_row(
    session: AsyncSession, owner_id: UUID, plugin_id: str
) -> HarnessPlugin:
    row = await session.scalar(
        select(HarnessPlugin).where(
            HarnessPlugin.owner_id == owner_id, HarnessPlugin.plugin_id == plugin_id
        )
    )
    if row is None:
        raise NotFoundError("plugin_not_found", "Plugin not found.")
    return row


async def delete_plugin(session: AsyncSession, owner_id: UUID, plugin_id: str) -> None:
    if plugin_id in {m.id for m in BUILTIN}:
        raise ConflictError("plugin_builtin", "Built-in plugins cannot be removed.")
    row = await get_row(session, owner_id, plugin_id)
    project_lists = await session.scalars(
        select(HarnessProject.plugins).where(HarnessProject.owner_id == owner_id)
    )
    if any(ref.get("pluginId") == plugin_id for refs in project_lists for ref in refs):
        raise ConflictError("plugin_in_use", "A project uses this plugin.")
    await session.delete(row)  # the secrets go with it (ON DELETE CASCADE)
    await session.commit()


@dataclass(frozen=True)
class PluginRecord:
    """What a workflow run needs of a stored plugin (P12.3c, P12.12)."""

    manifest: PluginManifest
    command: list[str]
    remote: RemoteSpec | None
    tool_policies: dict[str, str]


def remote_spec(row: HarnessPlugin) -> RemoteSpec | None:
    if row.remote is None:
        return None
    return RemoteSpec(url=row.remote["url"], auth_header=row.remote["authHeader"])


async def stored_plugin(
    session: AsyncSession, owner_id: UUID, plugin_id: str
) -> PluginRecord | None:
    """The owner's plugin, for a workflow run."""
    row = await session.scalar(
        select(HarnessPlugin).where(
            HarnessPlugin.owner_id == owner_id, HarnessPlugin.plugin_id == plugin_id
        )
    )
    if row is None:
        return None
    return PluginRecord(
        _manifest_of(row), list(row.command), remote_spec(row), dict(row.tool_policies)
    )


async def plugin_secrets(
    session: AsyncSession, cipher: TokenCipher | None, owner_id: UUID, plugin_id: str
) -> dict[str, str]:
    """Decrypted secrets of the owner's plugin; none without a cipher."""
    if cipher is None:
        return {}
    rows = await session.execute(
        select(HarnessPluginSecret.name, HarnessPluginSecret.ciphertext).where(
            HarnessPluginSecret.owner_id == owner_id,
            HarnessPluginSecret.plugin_id == plugin_id,
        )
    )
    values = {name: cipher.decrypt(ciphertext) for name, ciphertext in rows}
    return {name: value for name, value in values.items() if value}


def require_cipher(cipher: TokenCipher | None) -> TokenCipher:
    if cipher is None:
        raise ServiceUnavailableError(
            "credentials_unavailable", "Saving keys is not configured on this server"
        )
    return cipher


async def put_secret(
    session: AsyncSession,
    cipher: TokenCipher | None,
    owner_id: UUID,
    plugin_id: str,
    name: str,
    value: str,
) -> None:
    manifest = _manifest_of(await get_row(session, owner_id, plugin_id))
    if name not in manifest.required_secrets:
        raise UnprocessableError(
            "secret_not_declared", "The plugin does not declare this secret."
        )
    ciphertext = require_cipher(cipher).encrypt(value)
    row = insert(HarnessPluginSecret).values(
        owner_id=owner_id, plugin_id=plugin_id, name=name, ciphertext=ciphertext
    )
    await session.execute(
        row.on_conflict_do_update(
            index_elements=["owner_id", "plugin_id", "name"],
            set_={"ciphertext": ciphertext, "updated_at": func.now()},
        )
    )
    await session.commit()


async def delete_secret(
    session: AsyncSession, owner_id: UUID, plugin_id: str, name: str
) -> None:
    await get_row(session, owner_id, plugin_id)
    result = await session.execute(
        delete(HarnessPluginSecret).where(
            HarnessPluginSecret.owner_id == owner_id,
            HarnessPluginSecret.plugin_id == plugin_id,
            HarnessPluginSecret.name == name,
        )
    )
    if result.rowcount == 0:  # type: ignore[attr-defined]
        await session.rollback()
        raise NotFoundError("secret_not_found", "Secret not found.")
    await session.commit()


# ---- control files ----


async def _control_dir(
    session: AsyncSession, data_dir: Path, owner_id: UUID, project_id: UUID
) -> Path:
    await projects.get_project(session, owner_id, project_id)
    return folders.area_dir(data_dir, project_id, "control")


def _invalid_path() -> UnprocessableError:
    return UnprocessableError(
        "control_path_invalid", "Only AGENTS.md, skills, prompts and nodes files."
    )


_KINDS: dict[str, FileKind] = {
    "AGENTS.md": "agents",
    "skills": "skill",
    "prompts": "prompt",
    "nodes": "node",
}


def _entry_of(control_dir: Path, path: str, error: str | None) -> ControlFile:
    """Size and hash of a valid file; invalid ones report only their error."""
    size, sha = 0, ""
    if error is None:
        data = (control_dir / path).read_bytes()
        size, sha = len(data), hashlib.sha256(data).hexdigest()
    return ControlFile(
        path=path,
        kind=_KINDS[path.split("/")[0]],
        size=size,
        sha256=sha,
        valid=error is None,
        error=error,
    )


# never the OSError text: it holds a host path
_UNREADABLE = "hooks.json cannot be read."


def _hooks_state(control_dir: Path) -> HooksState:
    try:
        return HooksState(valid=True, count=len(load_hooks(control_dir)))
    except ValidationError as error:
        return HooksState(valid=False, count=0, error=_summary(error))
    except OSError:
        return HooksState(valid=False, count=0, error=_UNREADABLE)
    except ValueError as error:
        return HooksState(valid=False, count=0, error=str(error))


async def scan(
    session: AsyncSession, data_dir: Path, owner_id: UUID, project_id: UUID
) -> ControlScan:
    folder = await _control_dir(session, data_dir, owner_id, project_id)
    result = scan_control(folder)
    files = [_entry_of(folder, f.path, None) for f in result.files] + [
        _entry_of(folder, e.path, e.message) for e in result.errors
    ]
    return ControlScan(
        files=sorted(files, key=lambda f: f.path),
        hooks=_hooks_state(folder),
        hash=hash_files(result.files),
    )


async def write_file(
    session: AsyncSession,
    data_dir: Path,
    owner_id: UUID,
    project_id: UUID,
    path: str,
    content: str,
) -> ControlFile:
    folder = await _control_dir(session, data_dir, owner_id, project_id)
    try:
        control.write_file(folder, path, content)
    except control.ControlPathError as error:
        raise _invalid_path() from error
    except control.ControlContentError as error:
        raise UnprocessableError("control_file_invalid", str(error)) from error
    return _entry_of(folder, path, None)


async def delete_file(
    session: AsyncSession,
    data_dir: Path,
    owner_id: UUID,
    project_id: UUID,
    path: str,
) -> None:
    folder = await _control_dir(session, data_dir, owner_id, project_id)
    try:
        found = control.delete_file(folder, path)
    except control.ControlPathError as error:
        raise _invalid_path() from error
    if not found:
        raise NotFoundError("file_not_found", "File not found.")


async def get_hooks(
    session: AsyncSession, data_dir: Path, owner_id: UUID, project_id: UUID
) -> list[dict[str, Any]]:
    folder = await _control_dir(session, data_dir, owner_id, project_id)
    try:
        hooks = load_hooks(folder)
    except ValidationError as error:
        raise UnprocessableError("hooks_invalid", _summary(error)) from error
    except OSError as error:
        raise UnprocessableError("hooks_invalid", _UNREADABLE) from error
    except ValueError as error:
        raise UnprocessableError("hooks_invalid", str(error)) from error
    return [h.model_dump(mode="json") for h in hooks]


async def put_hooks(
    session: AsyncSession,
    data_dir: Path,
    owner_id: UUID,
    project_id: UUID,
    body: object,
) -> list[dict[str, Any]]:
    folder = await _control_dir(session, data_dir, owner_id, project_id)
    if not isinstance(body, dict):
        raise UnprocessableError("hooks_invalid", "Body must be a JSON object.")
    try:
        hooks = parse_hooks(json.dumps(body))
    except ValidationError as error:
        raise UnprocessableError("hooks_invalid", _summary(error)) from error
    out = [h.model_dump(mode="json") for h in hooks]
    data = json.dumps({"hooks": out}, indent=2).encode()
    if len(data) > MAX_HOOKS_BYTES:
        raise UnprocessableError("hooks_invalid", "hooks.json is over 64 KiB.")
    try:
        control.write_hooks(folder, data)
    except control.ControlPathError as error:
        raise UnprocessableError("hooks_invalid", str(error)) from error
    except OSError as error:
        raise ConflictError(
            "control_write_failed", "hooks.json could not be written."
        ) from error
    return out


async def compose(
    session: AsyncSession,
    data_dir: Path,
    owner_id: UUID,
    project_id: UUID,
    node_id: str | None,
    role: str | None,
) -> ComposedInstructions:
    folder = await _control_dir(session, data_dir, owner_id, project_id)
    result = scan_control(folder)
    try:
        composed = result.compose(Scope(node_id, role))
    except ValueError as error:
        raise UnprocessableError(
            "control_file_invalid", "Invalid node id or role."
        ) from error
    used = [f for f in result.files if f.path in composed.files]
    return ComposedInstructions(
        text=composed.text, files=composed.files, hash=hash_files(used)
    )
