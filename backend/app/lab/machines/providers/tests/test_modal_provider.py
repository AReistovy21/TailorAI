"""ModalAdapter against a fake of the small Modal SDK surface (no network)."""

import inspect
import sys

import pytest

from app.lab.machines.providers.errors import (
    InstanceNotFoundError,
    InvalidProviderCredentialsError,
    ProviderUnavailableError,
)
from app.lab.machines.providers.modal_provider import (
    ModalProvider,
    build_modal_provider,
)
from app.lab.machines.providers.protocol import (
    ConnectionInfo,
    MachineProvider,
    RemoteInstance,
)

mx = pytest.importorskip("modal.exception", reason="the `modal` extra is not installed")

CREDS = {"token_id": "ak-good-id", "token_secret": "as-good-secret"}


class FakeModalSdk:
    """Behaves like the real SDK: raises `modal.exception` errors."""

    def __init__(self, running: list[str] | None = None) -> None:
        self.running = list(running or ["sb-1", "sb-2"])
        self.fail_with: Exception | None = None
        self.terminated: list[str] = []
        self.created: list[tuple[str, str | None, int]] = []

    def _check(self, token_id: str, token_secret: str) -> None:
        if self.fail_with is not None:
            raise self.fail_with
        if (token_id, token_secret) != (CREDS["token_id"], CREDS["token_secret"]):
            raise mx.AuthError("Token ID or secret is invalid")

    def check_keys(self, token_id: str, token_secret: str) -> None:
        self._check(token_id, token_secret)

    def list_running_ids(self, token_id: str, token_secret: str) -> list[str]:
        self._check(token_id, token_secret)
        return list(self.running)

    def find(self, token_id: str, token_secret: str, sandbox_id: str) -> None:
        self._check(token_id, token_secret)
        if sandbox_id not in self.running:
            raise mx.NotFoundError(f"Sandbox {sandbox_id} not found")

    def create(
        self,
        token_id: str,
        token_secret: str,
        app_name: str,
        gpu: str | None,
        timeout_seconds: int,
    ) -> str:
        self._check(token_id, token_secret)
        self.created.append((app_name, gpu, timeout_seconds))
        sandbox_id = f"sb-new-{len(self.created)}"
        self.running.append(sandbox_id)
        return sandbox_id

    def terminate(self, token_id: str, token_secret: str, sandbox_id: str) -> None:
        self.find(token_id, token_secret, sandbox_id)
        self.running.remove(sandbox_id)
        self.terminated.append(sandbox_id)


@pytest.fixture
def sdk() -> FakeModalSdk:
    return FakeModalSdk()


@pytest.fixture
def provider(sdk: FakeModalSdk) -> ModalProvider:
    return ModalProvider(sdk)


def test_modal_provider_given_fake_sdk_is_a_machine_provider(
    provider: ModalProvider,
) -> None:
    as_protocol: MachineProvider = provider
    meta = as_protocol.metadata()
    assert meta.id == "modal"
    assert meta.auth_fields == ("token_id", "token_secret")
    assert meta.supports_stop_start is False


def test_validate_credentials_given_good_keys_returns_valid(
    provider: ModalProvider,
) -> None:
    assert provider.validate_credentials(CREDS).is_valid is True


def test_validate_credentials_given_wrong_keys_returns_invalid(
    provider: ModalProvider,
) -> None:
    status = provider.validate_credentials({**CREDS, "token_secret": "as-wrong"})
    assert status.is_valid is False


def test_validate_credentials_given_permission_denied_returns_invalid(
    provider: ModalProvider, sdk: FakeModalSdk
) -> None:
    sdk.fail_with = mx.PermissionDeniedError("denied")
    assert provider.validate_credentials(CREDS).is_valid is False


def test_validate_credentials_given_missing_field_returns_invalid(
    provider: ModalProvider,
) -> None:
    assert provider.validate_credentials({"token_id": "ak-good-id"}).is_valid is False


def test_validate_credentials_given_unreachable_raises_unavailable(
    provider: ModalProvider, sdk: FakeModalSdk
) -> None:
    sdk.fail_with = mx.ConnectionError("cannot connect")
    with pytest.raises(ProviderUnavailableError):
        provider.validate_credentials(CREDS)


def test_list_instances_given_running_sandboxes_maps_them(
    provider: ModalProvider, sdk: FakeModalSdk
) -> None:
    instances = provider.list_instances(CREDS)
    assert instances == [
        RemoteInstance("sb-1", "modal", "sb-1", None, None, "running", None, None),
        RemoteInstance("sb-2", "modal", "sb-2", None, None, "running", None, None),
    ]
    assert sdk.terminated == []


def test_list_instances_given_none_running_returns_empty(sdk: FakeModalSdk) -> None:
    sdk.running = []
    assert ModalProvider(sdk).list_instances(CREDS) == []


def test_list_instances_given_wrong_keys_raises_invalid_credentials(
    provider: ModalProvider,
) -> None:
    with pytest.raises(InvalidProviderCredentialsError):
        provider.list_instances({**CREDS, "token_id": "ak-wrong"})


def test_list_instances_given_modal_internal_error_raises_unavailable(
    provider: ModalProvider, sdk: FakeModalSdk
) -> None:
    sdk.fail_with = mx.InternalError("boom")
    with pytest.raises(ProviderUnavailableError):
        provider.list_instances(CREDS)


def test_list_instances_given_network_os_error_raises_unavailable(
    provider: ModalProvider, sdk: FakeModalSdk
) -> None:
    sdk.fail_with = OSError("network down")
    with pytest.raises(ProviderUnavailableError):
        provider.list_instances(CREDS)


def test_stop_instance_given_running_sandbox_terminates_it(
    provider: ModalProvider, sdk: FakeModalSdk
) -> None:
    provider.stop_instance(CREDS, "sb-1")
    assert sdk.terminated == ["sb-1"]


def test_stop_instance_given_unknown_id_raises_instance_not_found(
    provider: ModalProvider,
) -> None:
    with pytest.raises(InstanceNotFoundError):
        provider.stop_instance(CREDS, "sb-missing")


def test_start_instance_given_gpu_preset_creates_a_one_hour_sandbox_on_a_small_gpu(
    provider: ModalProvider, sdk: FakeModalSdk
) -> None:
    started = provider.start_instance(CREDS, "gpu-small")

    assert sdk.created == [("tailorai", "T4", 3600)]
    assert started.instance_id == "sb-new-1"
    assert started.provider_id == "modal"
    assert started.status == "running"
    assert started.name == "tailorai-gpu-small"
    assert started.hourly_cost_usd is None  # the SDK gives no price


def test_start_instance_given_cpu_preset_asks_for_no_gpu(
    provider: ModalProvider, sdk: FakeModalSdk
) -> None:
    provider.start_instance(CREDS, "cpu")

    assert sdk.created == [("tailorai", None, 3600)]


def test_start_instance_given_an_unknown_preset_creates_nothing(
    provider: ModalProvider, sdk: FakeModalSdk
) -> None:
    with pytest.raises(InstanceNotFoundError):
        provider.start_instance(CREDS, "h100-x8")

    assert sdk.created == []
    assert sdk.running == ["sb-1", "sb-2"]


def test_start_instance_given_wrong_keys_raises_invalid_credentials(
    provider: ModalProvider, sdk: FakeModalSdk
) -> None:
    with pytest.raises(InvalidProviderCredentialsError):
        provider.start_instance({"token_id": "x", "token_secret": "y"}, "cpu")

    assert sdk.created == []


def test_start_instance_given_modal_error_raises_unavailable(
    provider: ModalProvider, sdk: FakeModalSdk
) -> None:
    sdk.fail_with = mx.ConnectionError("down")

    with pytest.raises(ProviderUnavailableError):
        provider.start_instance(CREDS, "cpu")


def test_get_connection_info_given_running_sandbox_returns_sandbox_kind(
    provider: ModalProvider,
) -> None:
    assert provider.get_connection_info(CREDS, "sb-2") == ConnectionInfo(kind="sandbox")


def test_get_connection_info_given_unknown_id_raises_instance_not_found(
    provider: ModalProvider,
) -> None:
    with pytest.raises(InstanceNotFoundError):
        provider.get_connection_info(CREDS, "sb-missing")


def test_errors_given_wrong_keys_never_carry_the_keys(
    provider: ModalProvider, sdk: FakeModalSdk
) -> None:
    secret_creds = {"token_id": "ak-leak-id", "token_secret": "as-leak-secret"}
    sdk.fail_with = mx.AuthError("bad token ak-leak-id as-leak-secret")
    with pytest.raises(InvalidProviderCredentialsError) as caught:
        provider.list_instances(secret_creds)
    assert "leak" not in f"{caught.value} {caught.value.__cause__}"
    # The SDK error stays only as a suppressed __context__: tracebacks hide it.
    assert caught.value.__suppress_context__ is True


def test_build_modal_provider_given_modal_installed_returns_adapter() -> None:
    built = build_modal_provider()
    assert built is not None
    assert built.metadata().id == "modal"


def test_build_modal_provider_given_modal_missing_returns_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(sys.modules, "modal", None)  # makes `import modal` fail
    assert build_modal_provider() is None


def test_real_modal_sdk_has_the_calls_the_adapter_uses() -> None:
    modal = pytest.importorskip("modal", reason="the `modal` extra is not installed")
    params = list(inspect.signature(modal.Client.from_credentials).parameters)
    assert params[-2:] == ["token_id", "token_secret"]
    assert callable(modal.Client.hello)
    assert "client" in inspect.signature(modal.Sandbox.list).parameters
    assert "client" in inspect.signature(modal.Sandbox.from_id).parameters
    assert callable(modal.Sandbox.terminate)
