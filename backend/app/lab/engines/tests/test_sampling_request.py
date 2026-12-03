"""P3.5b-1: temperature and system prompt in a generation request.

The contract, and the OpenAI-compatible adapter (vLLM goes through it).
"""

from collections.abc import Callable

import pytest

from app.lab.engines.adapters.openai_compatible.engine import (
    OpenAICompatibleEngine,
    OpenAICompatibleError,
)
from app.lab.engines.contract import GenerationRequest, TokenEvent
from app.lab.engines.tests.test_openai_compatible_chat import (
    CHAT,
    COMPLETIONS,
    Route,
    Server,
    _completion,
    _delta,
    _sse,
    _status,
    serve,  # noqa: F401  # the fixture
)

# The contract


def test_a_request_keeps_the_defaults_it_had() -> None:
    request = GenerationRequest("x", 8)
    assert request.temperature is None
    assert request.system_prompt is None


@pytest.mark.parametrize("temperature", [-0.1, float("nan"), float("inf")])
def test_a_bad_temperature_is_refused(temperature: float) -> None:
    with pytest.raises(ValueError):
        GenerationRequest("x", 8, temperature=temperature)


def test_a_system_prompt_needs_chat() -> None:
    with pytest.raises(ValueError):
        GenerationRequest("x", 8, system_prompt="Be brief.")


def test_an_empty_system_prompt_is_refused() -> None:
    with pytest.raises(ValueError):
        GenerationRequest("x", 8, chat=True, system_prompt="")


def test_zero_temperature_and_a_system_prompt_are_valid() -> None:
    request = GenerationRequest("x", 8, chat=True, temperature=0.0, system_prompt="s")
    assert (request.temperature, request.system_prompt) == (0.0, "s")


# The OpenAI-compatible adapter


def test_chat_sends_the_temperature_and_a_system_message_first(
    serve: Callable[[dict[str, Route]], Server],  # noqa: F811
) -> None:
    server = serve({CHAT: lambda h, b: _sse(h, [_delta("ok")])})
    engine = OpenAICompatibleEngine(server.base_url, "m")

    events = list(
        engine.stream(
            GenerationRequest(
                "Question", 8, chat=True, temperature=0.0, system_prompt="Judge."
            )
        )
    )

    assert events == [TokenEvent("ok")]
    body = server.requests[0][2]
    assert body["messages"] == [
        {"role": "system", "content": "Judge."},
        {"role": "user", "content": "Question"},
    ]
    assert body["temperature"] == 0.0


def test_raw_completion_sends_the_temperature(
    serve: Callable[[dict[str, Route]], Server],  # noqa: F811
) -> None:
    server = serve({COMPLETIONS: lambda h, b: _sse(h, [_completion("ok")])})

    list(
        OpenAICompatibleEngine(server.base_url, "m").stream(
            GenerationRequest("x", 8, temperature=0.0)
        )
    )

    assert server.requests[0][2]["temperature"] == 0.0


def test_without_a_temperature_the_body_does_not_carry_one(
    serve: Callable[[dict[str, Route]], Server],  # noqa: F811
) -> None:
    server = serve({CHAT: lambda h, b: _sse(h, [_delta("ok")])})

    list(
        OpenAICompatibleEngine(server.base_url, "m").stream(
            GenerationRequest("x", 8, chat=True)
        )
    )

    body = server.requests[0][2]
    assert "temperature" not in body
    assert body["messages"] == [{"role": "user", "content": "x"}]


@pytest.mark.parametrize("status", [400, 404])
def test_a_system_prompt_never_falls_back_to_the_raw_prompt(
    serve: Callable[[dict[str, Route]], Server],  # noqa: F811
    status: int,
) -> None:
    server = serve(
        {
            CHAT: lambda h, b: _status(h, status),
            COMPLETIONS: lambda h, b: _sse(h, [_completion("raw")]),
        }
    )
    engine = OpenAICompatibleEngine(server.base_url, "m")

    with pytest.raises(OpenAICompatibleError):
        list(engine.stream(GenerationRequest("x", 8, chat=True, system_prompt="s")))

    assert [r[1] for r in server.requests] == ["/v1/chat/completions"]
