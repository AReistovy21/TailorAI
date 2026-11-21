"""P1.19: Transformers adapter, against the real torch and transformers libraries.

The model is a tiny random GPT-2 built in a temp folder (no download, CPU only).
"""

import math
from collections.abc import Iterator
from pathlib import Path

import pytest
from tokenizers import Tokenizer, models, pre_tokenizers
from transformers import GPT2Config, GPT2LMHeadModel, PreTrainedTokenizerFast

from app.lab.engines.adapters import transformers as adapter
from app.lab.engines.adapters.transformers.engine import (
    TransformersEngine,
    TransformersError,
)
from app.lab.engines.contract import GenerationRequest
from app.lab.engines.registry import EngineRegistry

WORDS = ["<unk>", "<eos>", "the", "cat", "sat", "on", "mat", "a", "dog", "ran"]


@pytest.fixture(scope="module")
def model_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = tmp_path_factory.mktemp("tiny-gpt2")
    vocab = {word: index for index, word in enumerate(WORDS)}
    tokenizer = Tokenizer(models.WordLevel(vocab, unk_token="<unk>"))
    tokenizer.pre_tokenizer = pre_tokenizers.WhitespaceSplit()
    fast = PreTrainedTokenizerFast(  # type: ignore[no-untyped-call]
        tokenizer_object=tokenizer, unk_token="<unk>", eos_token="<eos>"
    )
    fast.save_pretrained(path)
    config = GPT2Config(
        vocab_size=len(WORDS), n_positions=64, n_embd=16, n_layer=1, n_head=2
    )
    GPT2LMHeadModel(config).save_pretrained(path, safe_serialization=True)
    return path


@pytest.fixture
def engine(model_dir: Path) -> Iterator[TransformersEngine]:
    created = TransformersEngine(model_dir, 64)
    yield created
    created.close()


def test_stream_yields_at_most_max_tokens_plain_events(
    engine: TransformersEngine,
) -> None:
    events = list(engine.stream(GenerationRequest("the cat", max_tokens=3)))

    assert 1 <= len(events) <= 3
    assert all(event.text and event.logprobs == () for event in events)


def test_stream_is_deterministic_for_the_same_prompt(
    engine: TransformersEngine,
) -> None:
    request = GenerationRequest("the cat sat", max_tokens=4)

    assert list(engine.stream(request)) == list(engine.stream(request))


def test_stream_with_top_logprobs_returns_sorted_log_probabilities_of_the_top_k(
    engine: TransformersEngine,
) -> None:
    events = list(
        engine.stream(GenerationRequest("the cat", max_tokens=2, top_logprobs=3))
    )

    for event in events:
        assert len(event.logprobs) == 3
        values = [item.logprob for item in event.logprobs]
        assert values == sorted(values, reverse=True)
        assert all(value <= 0 for value in values)
        assert sum(math.exp(value) for value in values) <= 1.0 + 1e-6
        # greedy decoding picks the most likely token, so it is the first logprob
        assert event.text.strip() == event.logprobs[0].token.strip()


def test_closing_the_generator_keeps_the_engine_usable(
    engine: TransformersEngine,
) -> None:
    stream = engine.stream(GenerationRequest("the cat", max_tokens=8))
    next(stream)
    stream.close()

    assert list(engine.stream(GenerationRequest("the cat", max_tokens=1)))


def test_close_is_idempotent_and_blocks_further_streams(model_dir: Path) -> None:
    created = TransformersEngine(model_dir, 64)

    created.close()
    created.close()

    with pytest.raises(TransformersError):
        list(created.stream(GenerationRequest("the cat", max_tokens=1)))


def test_start_given_a_missing_model_raises_without_the_absolute_path(
    tmp_path: Path,
) -> None:
    with pytest.raises(TransformersError) as caught:
        TransformersEngine(tmp_path / "nope", 64)

    assert str(tmp_path) not in str(caught.value)


def test_start_given_a_prompt_longer_than_the_context_raises_a_clear_error(
    model_dir: Path,
) -> None:
    created = TransformersEngine(model_dir, 4)
    try:
        with pytest.raises(TransformersError, match="context"):
            list(
                created.stream(GenerationRequest("the cat sat on a mat", max_tokens=1))
            )
    finally:
        created.close()


def test_register_lists_the_spec_with_safetensors_only_and_installs_the_factory(
    model_dir: Path,
) -> None:
    registry = EngineRegistry()

    adapter.register(registry)

    (spec,) = registry.specs()
    assert spec.name == "transformers"
    assert spec.capabilities.weight_formats == frozenset({"safetensors"})
    assert spec.capabilities.max_token_probabilities >= 1
    assert registry.is_installed("transformers")
    created = registry.create("transformers", str(model_dir), 64)
    try:
        assert list(created.stream(GenerationRequest("the cat", max_tokens=1)))
    finally:
        created.close()
