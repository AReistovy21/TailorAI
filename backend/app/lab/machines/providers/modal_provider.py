"""Modal adapter (D9): the user's Sandboxes, created from a preset, listed and ended.

The `modal` package is an optional extra: it is imported only inside the calls
that need it, so this module loads without it.
"""

import importlib.util
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Protocol

from app.lab.machines.providers.errors import (
    InstanceNotFoundError,
    InvalidProviderCredentialsError,
    ProviderUnavailableError,
)
from app.lab.machines.providers.protocol import (
    ConnectionInfo,
    Credentials,
    MachineProvider,
    ProviderAccountStatus,
    ProviderMetadata,
    RemoteInstance,
)

_METADATA = ProviderMetadata(
    id="modal",
    display_name="Modal",
    auth_fields=("token_id", "token_secret"),
    supports_stop_start=False,
)


class ModalSdk(Protocol):
    """The few Modal SDK calls the adapter uses; they raise `modal.exception` errors."""

    def check_keys(self, token_id: str, token_secret: str) -> None: ...

    def list_running_ids(self, token_id: str, token_secret: str) -> list[str]: ...

    def find(self, token_id: str, token_secret: str, sandbox_id: str) -> None: ...

    def create(
        self,
        token_id: str,
        token_secret: str,
        app_name: str,
        gpu: str | None,
        timeout_seconds: int,
    ) -> str: ...

    def terminate(self, token_id: str, token_secret: str, sandbox_id: str) -> None: ...


# Chosen by the owner (2026-11-23): all Sandboxes live in one app, last one hour, and
# the user picks a preset instead of typing a GPU. The `instance_id` of a start is the
# preset name; more presets (or a UI to choose) come with a later step.
APP_NAME = "tailorai"
SANDBOX_TIMEOUT_SECONDS = 60 * 60
PRESETS: dict[str, str | None] = {"cpu": None, "gpu-small": "T4"}


class ModalProvider:
    """`MachineProvider` for Modal; a Sandbox is created and terminated."""

    def __init__(self, sdk: ModalSdk) -> None:
        self._sdk = sdk

    def metadata(self) -> ProviderMetadata:
        return _METADATA

    def validate_credentials(self, creds: Credentials) -> ProviderAccountStatus:
        try:
            with _modal_errors():
                self._sdk.check_keys(*_keys(creds))
        except InvalidProviderCredentialsError:
            return ProviderAccountStatus(is_valid=False)
        return ProviderAccountStatus(is_valid=True)

    def list_instances(self, creds: Credentials) -> list[RemoteInstance]:
        with _modal_errors():
            ids = self._sdk.list_running_ids(*_keys(creds))
        # The SDK gives no GPU, size or price for a Sandbox: those stay None.
        return [
            RemoteInstance(sid, "modal", sid, None, None, "running", None, None)
            for sid in ids
        ]

    def start_instance(self, creds: Credentials, instance_id: str) -> RemoteInstance:
        """Create a Sandbox from the preset `instance_id`; the user pays for it."""
        if instance_id not in PRESETS:
            raise InstanceNotFoundError()
        with _modal_errors():
            sandbox_id = self._sdk.create(
                *_keys(creds), APP_NAME, PRESETS[instance_id], SANDBOX_TIMEOUT_SECONDS
            )
        return RemoteInstance(
            sandbox_id,
            "modal",
            f"{APP_NAME}-{instance_id}",
            None,
            None,
            "running",
            None,
            None,
        )

    def stop_instance(self, creds: Credentials, instance_id: str) -> None:
        with _modal_errors():
            self._sdk.terminate(*_keys(creds), instance_id)

    def get_connection_info(
        self, creds: Credentials, instance_id: str
    ) -> ConnectionInfo:
        with _modal_errors():
            self._sdk.find(*_keys(creds), instance_id)
        return ConnectionInfo(kind="sandbox")


class _SdkClient:
    """`ModalSdk` over the real `modal` package; one short-lived client per call."""

    def check_keys(self, token_id: str, token_secret: str) -> None:
        import modal

        # from_credentials does not contact Modal; hello() is what checks the keys.
        with modal.Client.from_credentials(token_id, token_secret) as client:
            client.hello()

    def list_running_ids(self, token_id: str, token_secret: str) -> list[str]:
        import modal

        with modal.Client.from_credentials(token_id, token_secret) as client:
            return [sb.object_id for sb in modal.Sandbox.list(client=client)]

    def find(self, token_id: str, token_secret: str, sandbox_id: str) -> None:
        import modal

        with modal.Client.from_credentials(token_id, token_secret) as client:
            modal.Sandbox.from_id(sandbox_id, client=client)

    def create(
        self,
        token_id: str,
        token_secret: str,
        app_name: str,
        gpu: str | None,
        timeout_seconds: int,
    ) -> str:
        import modal

        with modal.Client.from_credentials(token_id, token_secret) as client:
            app = modal.App.lookup(app_name, create_if_missing=True, client=client)
            # `sleep infinity` keeps it alive until the timeout or an explicit end.
            sandbox = modal.Sandbox.create(
                "sleep",
                "infinity",
                app=app,
                image=modal.Image.debian_slim(),
                gpu=gpu,
                timeout=timeout_seconds,
                client=client,
            )
            return str(sandbox.object_id)

    def terminate(self, token_id: str, token_secret: str, sandbox_id: str) -> None:
        import modal

        with modal.Client.from_credentials(token_id, token_secret) as client:
            modal.Sandbox.from_id(sandbox_id, client=client).terminate()


def _keys(creds: Credentials) -> tuple[str, str]:
    token_id = creds.get("token_id", "")
    token_secret = creds.get("token_secret", "")
    if not token_id or not token_secret:
        raise InvalidProviderCredentialsError()
    return token_id, token_secret


@contextmanager
def _modal_errors() -> Iterator[None]:
    """Turn Modal's errors into the provider errors; `from None` drops their text."""
    from modal import exception as mx

    try:
        yield
    except (mx.AuthError, mx.PermissionDeniedError):
        raise InvalidProviderCredentialsError() from None
    except mx.NotFoundError:
        raise InstanceNotFoundError() from None
    except (mx.Error, OSError):
        raise ProviderUnavailableError() from None


def build_modal_provider() -> MachineProvider | None:
    """The Modal adapter, or None when the `modal` extra is not installed."""
    # find_spec, not import: importing `modal` changes the event loop policy on Windows.
    if importlib.util.find_spec("modal") is None:
        return None
    return ModalProvider(_SdkClient())
