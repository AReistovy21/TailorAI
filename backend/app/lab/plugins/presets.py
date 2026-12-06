"""Presets of the HTTP API plugin: data files, validated before they are used.

A preset names the hosts, the paths and the auth header of one service; the
adapter builds every call from it, so the model never supplies a URL.
"""

import re
from functools import cache
from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from pydantic.alias_generators import to_camel

from app.lab.plugins.manifest import (
    Capability,
    NodeSpec,
    Permissions,
    PluginId,
    PluginManifest,
    SecretName,
)

PRESETS_DIR = Path(__file__).parent / "presets"
_PLACEHOLDER = re.compile(r"\{([a-z_][a-z0-9_]*)\}")
_PATH = re.compile(r"^/[A-Za-z0-9._~/{}-]*$")  # no scheme, host, query or fragment
_HEADER = re.compile(r"^[A-Za-z][A-Za-z0-9-]*$")
_FORBIDDEN_HEADERS = {
    "host",
    "content-length",
    "transfer-encoding",
    "connection",
    "cookie",
    "proxy-authorization",
}


class PresetError(ValueError):
    """A preset file is not valid."""


class _Model(BaseModel):
    model_config = ConfigDict(
        extra="forbid", alias_generator=to_camel, populate_by_name=True, frozen=True
    )


class HttpCall(_Model):
    """How one tool becomes an HTTPS request."""

    method: Literal["GET", "POST", "PUT", "PATCH", "DELETE"]
    host: str
    path: str = Field(max_length=300)
    # query parameter -> argument; body key (dotted for nesting) -> argument
    query: dict[str, str] = Field(default_factory=dict)
    body: dict[str, str] = Field(default_factory=dict)
    fixed_body: dict[str, str] = Field(default_factory=dict)  # constants, not args
    headers: dict[str, str] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _safe(self) -> Self:
        if not _PATH.fullmatch(self.path) or "//" in self.path or ".." in self.path:
            raise ValueError("path must be a plain absolute path template")
        for name, value in self.headers.items():
            if not _HEADER.fullmatch(name) or name.lower() in _FORBIDDEN_HEADERS:
                raise ValueError(f"header {name} is not allowed")
            if "\r" in value or "\n" in value:
                raise ValueError("header values are one line")
        return self

    @property
    def path_args(self) -> list[str]:
        return _PLACEHOLDER.findall(self.path)


class PresetTool(_Model):
    id: PluginId
    title: str = Field(max_length=200)
    description: str = Field(max_length=500)
    writes: bool = False
    destructive: bool = False
    input_schema: dict[str, object]
    call: HttpCall
    # path arguments that may hold `/` (a file path); only the catalog sets this
    path_args: list[str] = Field(default_factory=list)


class Auth(_Model):
    """The one header that carries the secret."""

    header: str
    prefix: str = ""
    secret: SecretName


class Preset(_Model):
    preset_id: PluginId
    group: Literal["code_host", "cloud", "data", "tools"]
    name: str = Field(min_length=1, max_length=200)
    description: str = Field(max_length=500)
    version: str = Field(min_length=1, max_length=50)
    capabilities: list[Capability]
    required_secrets: list[SecretName]
    permissions: Permissions
    auth: Auth
    tools: list[PresetTool]

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.auth.secret not in self.required_secrets:
            raise ValueError("auth secret must be a required secret")
        if not _HEADER.fullmatch(self.auth.header):
            raise ValueError("auth header is not valid")
        for tool in self.tools:
            call, props = tool.call, _properties(tool.input_schema)
            if call.host not in self.permissions.network_hosts:
                raise ValueError(f"{tool.id}: host is not in networkHosts")
            if call.host == "localhost" or call.host.replace(".", "").isdigit():
                raise ValueError(f"{tool.id}: host must be a public DNS name")
            if not set(call.path_args) <= set(tool.input_schema.get("required", [])):  # type: ignore[call-overload]
                raise ValueError(f"{tool.id}: path arguments must be required")
            if not set(tool.path_args) <= set(call.path_args):
                raise ValueError(f"{tool.id}: pathArgs must be path arguments")
            if {h.lower() for h in call.headers} & {self.auth.header.lower()}:
                raise ValueError(f"{tool.id}: fixed headers cannot set the auth")
            named = {*call.path_args, *call.query.values(), *call.body.values()}
            if not named <= props.keys() or props.keys() - named:
                raise ValueError(f"{tool.id}: schema and call use different args")
        return self

    def manifest(self) -> PluginManifest:
        return PluginManifest(
            id=self.preset_id,
            name=self.name,
            version=self.version,
            kind="native",
            capabilities=self.capabilities,
            nodes=[
                NodeSpec(
                    id=t.id,
                    title=t.title,
                    category=self.group,
                    input_schema=t.input_schema,
                    writes=t.writes,
                    destructive=t.destructive,
                )
                for t in self.tools
            ],
            required_secrets=self.required_secrets,
            permissions=self.permissions,
        )


def _properties(schema: dict[str, object]) -> dict[str, object]:
    props = schema.get("properties", {})
    return props if isinstance(props, dict) else {}


def parse_preset(raw: str | bytes) -> Preset:
    try:
        return Preset.model_validate_json(raw)
    except ValidationError as error:
        raise PresetError(str(error)) from error


@cache
def load_presets() -> tuple[Preset, ...]:
    """Every preset file, ordered by group then name."""
    found = [parse_preset(p.read_bytes()) for p in sorted(PRESETS_DIR.glob("*.json"))]
    ids = [p.preset_id for p in found]
    if len(ids) != len(set(ids)):
        raise PresetError("preset ids must be unique")
    order = ["code_host", "cloud", "data", "tools"]
    return tuple(sorted(found, key=lambda p: (order.index(p.group), p.name)))


def get_preset(preset_id: str) -> Preset | None:
    return next((p for p in load_presets() if p.preset_id == preset_id), None)
