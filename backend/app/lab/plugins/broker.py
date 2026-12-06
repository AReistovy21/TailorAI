"""Credential broker and approval policy (D14): the model never sees a secret.

Secret values are never logged nor put in an exception; only their names are.
"""

import base64
from collections.abc import Iterable
from typing import Literal, Protocol

from app.lab.plugins.manifest import PluginManifest

type Decision = Literal["allow", "ask", "deny"]

REDACTED: str = "***"


class SecretStore(Protocol):
    """Where secret values live (injected; the real one is encrypted at rest)."""

    def get(self, name: str) -> str | None:
        """The value of `name`, or None when it is not set."""
        ...


class MissingSecretError(LookupError):
    """Some secrets the manifest requires are not set; carries their names only."""

    def __init__(self, names: list[str]) -> None:
        super().__init__(f"missing secrets: {', '.join(names)}")
        self.names = names


class CredentialBroker:
    """Hands a plugin exactly the secrets its manifest requires."""

    def __init__(self, store: SecretStore) -> None:
        self._store = store

    def resolve(self, manifest: PluginManifest) -> dict[str, str]:
        """The required secrets by name; `MissingSecretError` if any is unset."""
        values = {name: self._store.get(name) for name in manifest.required_secrets}
        missing = sorted(name for name, value in values.items() if not value)
        if missing:
            raise MissingSecretError(missing)
        return {name: value for name, value in values.items() if value}


class ApprovalPolicy:
    """Whether a tool call runs, waits for the user, or is refused."""

    def decide(
        self, manifest: PluginManifest, tool: str, override: Decision | None = None
    ) -> Decision:
        """Undeclared tools deny, whatever the override; else the user's override
        wins; else writing or destructive tools ask and read-only ones allow."""
        node = next((n for n in manifest.nodes if n.id == tool), None)
        if node is None:
            return "deny"
        if override is not None:
            return override
        return "ask" if node.writes or node.destructive else "allow"


def _encodings(secret: str) -> set[str]:
    raw = secret.encode()
    encoded = {base64.b64encode(raw).decode(), base64.urlsafe_b64encode(raw).decode()}
    return {secret} | encoded | {e.rstrip("=") for e in encoded}


def redact(text: str, secrets: Iterable[str]) -> str:
    """Replace every secret value, and its base64 forms, with `***`.

    shortcut: catches base64 of the secret alone (as in `Basic` headers), not a
    secret embedded inside a longer base64 blob; upgrade if such leaks show up.
    """
    needles: set[str] = set()
    for secret in secrets:
        if secret:
            needles |= _encodings(secret)
    for needle in sorted(needles, key=len, reverse=True):
        text = text.replace(needle, REDACTED)
    return text
