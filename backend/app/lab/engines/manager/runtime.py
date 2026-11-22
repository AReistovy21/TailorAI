"""Adapters: the app's InferenceConfig as the exact arguments of one engine."""

import re
from collections.abc import Sequence
from typing import Protocol

from app.lab.engines.manager.domain import (
    PLACEHOLDERS,
    InferenceConfig,
    InstalledEngine,
)
from app.lab.engines.manager.errors import InvalidLaunchTemplateError

LOOPBACK = "127.0.0.1"
LOOPBACK_NAMES = (LOOPBACK, "localhost")
_PLACEHOLDER = re.compile(r"\{([^{}]*)\}")


class EngineRuntimeAdapter(Protocol):
    def build_args(
        self, engine: InstalledEngine, config: InferenceConfig, host: str = LOOPBACK
    ) -> list[str]: ...


def _host_value(template: Sequence[str], index: int) -> str | None:
    token = template[index]
    if token == "--host":
        return template[index + 1] if index + 1 < len(template) else ""
    return token.removeprefix("--host=") if token.startswith("--host=") else None


def validate_template(template: Sequence[str]) -> None:
    """Known placeholders only, and a server that listens on this machine only."""
    for index, token in enumerate(template):
        if any(name not in PLACEHOLDERS for name in _PLACEHOLDER.findall(token)):
            raise InvalidLaunchTemplateError("unknown placeholder")
        host = _host_value(template, index)
        if host is not None and host not in LOOPBACK_NAMES:
            raise InvalidLaunchTemplateError("host must be loopback")


def _fill(template: Sequence[str], config: InferenceConfig) -> list[str]:
    values = {
        "model_path": config.model_path,
        "port": str(config.port),
        "gpu_layers": str(config.gpu_layers),
        "ctx_size": str(config.context_size),
    }
    # One template token stays one argument: a model path with spaces or `;` is
    # never split or interpreted, and the values are not substituted again.
    return [_PLACEHOLDER.sub(lambda m: values[m.group(1)], token) for token in template]


def _has_host(args: Sequence[str]) -> bool:
    return any(a == "--host" or a.startswith("--host=") for a in args)


class _LoopbackAdapter:
    """Fills the template and makes the server listen only where we say."""

    def build_args(
        self, engine: InstalledEngine, config: InferenceConfig, host: str = LOOPBACK
    ) -> list[str]:
        args = _fill(engine.launch_args_template, config)
        if not _has_host(args):
            args = ["--host", host, *args]
        return [*args, *config.extra_flags]


class LlamaCppAdapter(_LoopbackAdapter):
    """llama-server style flags (`--model`, `--port`, `-ngl`, `-c`)."""


class VllmAdapter(_LoopbackAdapter):
    """vLLM / OpenAI-server style flags (`--model`, `--port`, `--max-model-len`)."""


class CustomCliAdapter:
    """The user's own template, used exactly; the user is responsible for the host."""

    def build_args(
        self, engine: InstalledEngine, config: InferenceConfig, host: str = LOOPBACK
    ) -> list[str]:
        return [*_fill(engine.launch_args_template, config), *config.extra_flags]


def adapter_for(api_style: str) -> EngineRuntimeAdapter:
    adapters: dict[str, EngineRuntimeAdapter] = {
        "llama_cpp": LlamaCppAdapter(),
        "openai": VllmAdapter(),
        "custom": CustomCliAdapter(),
    }
    try:
        return adapters[api_style]
    except KeyError:
        raise InvalidLaunchTemplateError("unknown api style") from None
