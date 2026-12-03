"""P1.19: Transformers adapter, against the real torch and transformers libraries.

The model is a tiny random GPT-2 built in a temp folder (no download, CPU only).
"""

import importlib.util
import math
from collections.abc import Iterator
from pathlib import Path

import pytest
import torch
from tokenizers import Tokenizer, decoders, models, pre_tokenizers, trainers
from transformers import GPT2Config, GPT2LMHeadModel, PreTrainedTokenizerFast

from app.lab.engines.adapters import transformers as adapter
from app.lab.engines.adapters.transformers.engine import (
    TextStream,
    TransformersEngine,
    TransformersError,
)
from app.lab.engines.contract import GenerationRequest
from app.lab.engines.registry import EngineRegistry

WORDS = ["<unk>", "<eos>", "the", "cat", "sat", "on", "mat", "a", "dog", "ran"]
BPE_LINES = ["the cat sat on the mat", "a dog ran to the cat", "the dog sat"]


@pytest.fixture(scope="module")
def model_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = tmp_path_factory.mktemp("tiny-gpt2")
    vocab = {word: index for index, word in enumerate(WORDS)}
    tokenizer = Tokenizer(models.WordLevel(vocab, unk_token="<unk>"))
    tokenizer.pre_tokenizer = pre_tokenizers.WhitespaceSplit()
    fast = PreTrainedTokenizerFast(  # type: ignore[no-untyped-call]  # transformers leaves __init__ untyped
        tokenizer_object=tokenizer, unk_token="<unk>", eos_token="<eos>"
    )
    return _save_tiny_gpt2(path, fast)


def _save_tiny_gpt2(path: Path, fast: PreTrainedTokenizerFast) -> Path:
    fast.save_pretrained(path)
    torch.manual_seed(6)  # the same random weights on every run
    config = GPT2Config(
        vocab_size=len(fast), n_positions=64, n_embd=16, n_layer=1, n_head=2
    )
    GPT2LMHeadModel(config).save_pretrained(path, safe_serialization=True)
    return path


@pytest.fixture(scope="module")
def bpe_tokenizer() -> PreTrainedTokenizerFast:
    """A tiny byte-level BPE trained in memory: unmerged characters split into bytes."""
    tokenizer = Tokenizer(models.BPE())
    tokenizer.pre_tokenizer = pre_tokenizers.ByteLevel(add_prefix_space=False)
    tokenizer.decoder = decoders.ByteLevel()
    trainer = trainers.BpeTrainer(
        vocab_size=300,
        special_tokens=["<eos>"],
        initial_alphabet=pre_tokenizers.ByteLevel.alphabet(),
    )
    tokenizer.train_from_iterator(BPE_LINES, trainer)
    return PreTrainedTokenizerFast(  # type: ignore[no-untyped-call]  # transformers leaves __init__ untyped
        tokenizer_object=tokenizer, eos_token="<eos>"
    )


@pytest.fixture(scope="module")
def bpe_model_dir(
    tmp_path_factory: pytest.TempPathFactory, bpe_tokenizer: PreTrainedTokenizerFast
) -> Path:
    return _save_tiny_gpt2(tmp_path_factory.mktemp("tiny-bpe-gpt2"), bpe_tokenizer)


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


def _push_all(stream: TextStream, token_ids: list[int]) -> list[str]:
    return [stream.push(token_id) for token_id in token_ids] + [stream.flush()]


def test_text_stream_keeps_the_spaces_between_words(
    bpe_tokenizer: PreTrainedTokenizerFast,
) -> None:
    token_ids = bpe_tokenizer("the cat sat on the mat").input_ids

    pieces = _push_all(TextStream(bpe_tokenizer), token_ids)

    assert "".join(pieces) == "the cat sat on the mat"


def test_text_stream_never_emits_half_of_a_multi_byte_character(
    bpe_tokenizer: PreTrainedTokenizerFast,
) -> None:
    token_ids = bpe_tokenizer("the cat €").input_ids
    # the trainer never saw "€": its three UTF-8 bytes are three tokens
    assert len(bpe_tokenizer(" €").input_ids) > 1

    pieces = _push_all(TextStream(bpe_tokenizer), token_ids)

    assert all("\ufffd" not in piece for piece in pieces)
    assert "".join(pieces) == "the cat €"


def test_stream_text_equals_the_decode_of_the_whole_greedy_answer(
    bpe_model_dir: Path, bpe_tokenizer: PreTrainedTokenizerFast
) -> None:
    prompt_ids = bpe_tokenizer("the cat", return_tensors="pt").input_ids
    reference = GPT2LMHeadModel.from_pretrained(bpe_model_dir)  # loads in eval mode
    with torch.no_grad():
        output = reference.generate(
            prompt_ids,
            attention_mask=torch.ones_like(prompt_ids),
            max_new_tokens=16,
            do_sample=False,
            eos_token_id=bpe_tokenizer.eos_token_id,
            pad_token_id=bpe_tokenizer.eos_token_id,
        )
    expected = bpe_tokenizer.decode(
        output[0, prompt_ids.shape[1] :].tolist(), skip_special_tokens=True
    )
    created = TransformersEngine(bpe_model_dir, 64)
    try:
        events = list(created.stream(GenerationRequest("the cat", max_tokens=16)))
    finally:
        created.close()

    assert "".join(event.text for event in events) == expected


@pytest.mark.parametrize("missing", ["torch", "transformers"])
def test_register_given_an_optional_library_missing_lists_but_does_not_install(
    monkeypatch: pytest.MonkeyPatch, missing: str
) -> None:
    monkeypatch.setattr(
        "app.lab.engines.adapters.transformers.find_spec",
        lambda name: None if name == missing else importlib.util.find_spec(name),
    )
    registry = EngineRegistry()

    adapter.register(registry)

    assert [spec.name for spec in registry.specs()] == ["transformers"]
    assert not registry.is_installed("transformers")


# P1.26 F4: a chat request goes through the tokenizer's chat template when it has one.
TEMPLATE = (
    "{% for m in messages %}the {{ m['content'] }}{% endfor %}"
    "{% if add_generation_prompt %} cat{% endif %}"
)


@pytest.fixture(scope="module")
def chat_model_dir(tmp_path_factory: pytest.TempPathFactory, model_dir: Path) -> Path:
    path = tmp_path_factory.mktemp("tiny-chat-gpt2")
    fast = PreTrainedTokenizerFast.from_pretrained(model_dir)
    fast.chat_template = TEMPLATE
    return _save_tiny_gpt2(path, fast)  # same seed: the same weights as model_dir


def _tokens(engine: TransformersEngine, prompt: str, *, chat: bool) -> list[object]:
    request = GenerationRequest(prompt, max_tokens=3, top_logprobs=3, chat=chat)
    return list(engine.stream(request))


def test_stream_given_chat_and_a_template_decodes_the_templated_prompt(
    chat_model_dir: Path,
) -> None:
    engine = TransformersEngine(chat_model_dir, 64)
    try:
        chat = _tokens(engine, "dog", chat=True)
        templated = _tokens(engine, "the dog cat", chat=False)
        raw = _tokens(engine, "dog", chat=False)
    finally:
        engine.close()

    assert chat == templated
    assert chat != raw


def test_stream_given_chat_and_no_template_sends_the_prompt_as_is(
    engine: TransformersEngine,
) -> None:
    assert _tokens(engine, "the dog", chat=True) == _tokens(
        engine, "the dog", chat=False
    )


# P3.5b-1: temperature and system prompt. The engine decodes greedily.


def test_stream_given_a_temperature_above_zero_refuses_to_sample(
    engine: TransformersEngine,
) -> None:
    with pytest.raises(TransformersError):
        list(engine.stream(GenerationRequest("the cat", 3, temperature=0.7)))


@pytest.mark.parametrize("temperature", [None, 0.0])
def test_stream_given_no_or_zero_temperature_decodes_greedily(
    engine: TransformersEngine, temperature: float | None
) -> None:
    request = GenerationRequest("the cat", 3, top_logprobs=3, temperature=temperature)

    assert list(engine.stream(request)) == list(
        engine.stream(GenerationRequest("the cat", 3, top_logprobs=3))
    )


def test_stream_given_a_system_prompt_puts_it_in_the_chat_template(
    chat_model_dir: Path,
) -> None:
    engine = TransformersEngine(chat_model_dir, 64)
    try:
        request = GenerationRequest(
            # the template joins turns with no separator: the space ends the turn
            "dog",
            3,
            top_logprobs=3,
            chat=True,
            system_prompt="mat ",
        )
        chat = list(engine.stream(request))
        templated = _tokens(engine, "the mat the dog cat", chat=False)
        without_system = _tokens(engine, "dog", chat=True)
    finally:
        engine.close()

    assert chat == templated
    assert chat != without_system


def test_stream_given_a_system_prompt_and_no_template_raises(
    engine: TransformersEngine,
) -> None:
    request = GenerationRequest("the dog", 3, chat=True, system_prompt="mat")

    with pytest.raises(TransformersError):
        list(engine.stream(request))
