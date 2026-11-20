"""Turning the app's InferenceConfig into the arguments of one engine."""

import pytest

from app.lab.engines.manager.domain import InferenceConfig, InstalledEngine, Provider
from app.lab.engines.manager.errors import InvalidLaunchTemplateError
from app.lab.engines.manager.runtime import (
    CustomCliAdapter,
    LlamaCppAdapter,
    VllmAdapter,
    adapter_for,
    validate_template,
)

CONFIG = InferenceConfig(
    model_path="/m/my model; rm -rf.gguf",
    port=8081,
    gpu_layers=99,
    context_size=2048,
    extra_flags=("--flash-attn",),
)


def _engine(template: tuple[str, ...], api_style: str = "llama_cpp") -> InstalledEngine:
    return InstalledEngine(
        id="e",
        name="e",
        provider=Provider.GITHUB,
        version="1",
        supported_formats=("gguf",),
        executable_path="/x/srv",
        launch_args_template=template,
        health_endpoint="/health",
        api_style=api_style,
    )


TEMPLATE = (
    "--model",
    "{model_path}",
    "--port",
    "{port}",
    "-ngl",
    "{gpu_layers}",
    "-c",
    "{ctx_size}",
)


def test_llama_cpp_adapter_fills_the_template_binds_to_loopback_and_appends_flags() -> (
    None
):
    args = LlamaCppAdapter().build_args(_engine(TEMPLATE), CONFIG)

    assert args == [
        "--host",
        "127.0.0.1",
        "--model",
        "/m/my model; rm -rf.gguf",  # one argument, never split or interpreted
        "--port",
        "8081",
        "-ngl",
        "99",
        "-c",
        "2048",
        "--flash-attn",
    ]


def test_llama_cpp_adapter_given_a_template_with_a_host_does_not_add_another() -> None:
    template = ("--host", "127.0.0.1", "--model", "{model_path}")

    args = LlamaCppAdapter().build_args(_engine(template), CONFIG)

    assert args.count("--host") == 1


def test_vllm_adapter_binds_to_loopback_too() -> None:
    template = ("--model", "{model_path}", "--port", "{port}")

    args = VllmAdapter().build_args(_engine(template, "openai"), CONFIG)

    assert args[:2] == ["--host", "127.0.0.1"]
    assert "8081" in args


def test_custom_adapter_uses_the_template_exactly() -> None:
    template = ("serve", "{model_path}", "{port}")

    args = CustomCliAdapter().build_args(_engine(template, "custom"), CONFIG)

    assert args == ["serve", "/m/my model; rm -rf.gguf", "8081", "--flash-attn"]


@pytest.mark.parametrize(
    ("style", "cls"),
    [
        ("llama_cpp", LlamaCppAdapter),
        ("openai", VllmAdapter),
        ("custom", CustomCliAdapter),
    ],
)
def test_adapter_for_returns_the_adapter_of_the_api_style(
    style: str, cls: type
) -> None:
    assert isinstance(adapter_for(style), cls)


def test_adapter_for_given_an_unknown_style_raises() -> None:
    with pytest.raises(InvalidLaunchTemplateError):
        adapter_for("soap")


def test_validate_template_given_an_unknown_placeholder_raises() -> None:
    with pytest.raises(InvalidLaunchTemplateError):
        validate_template(("--x", "{home}"))


def test_validate_template_given_known_placeholders_passes() -> None:
    validate_template(TEMPLATE)


def test_validate_template_given_a_placeholder_inside_a_word_is_allowed() -> None:
    validate_template(("--model={model_path}",))
