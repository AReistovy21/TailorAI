"""P3.5a: `LogitsSourceLM`, lm-eval's `LM` over a `TextLogitsSource`.

Expected values come from the fraction table in `fakes.py`, worked out by hand:
row i of the logits is P(next | token i), so a continuation token is scored by the
row of the token before it.
"""

import math
from collections.abc import Iterator
from pathlib import Path

import numpy as np
import pytest
import torch
from lm_eval.api.instance import Instance  # type: ignore[import-untyped]  # lm-eval ships no type hints
from transformers import LlamaForCausalLM

from app.core.errors import DomainError
from app.lab.evaluation.benchmarks.lm import LogitsSourceLM, TextLogitsSource
from app.lab.evaluation.benchmarks.tests.fakes import ALPHABET, CharSource
from app.lab.evaluation.sources.tests.test_transformers_source import (
    WORDS,
    _save_tiny_llama,
)
from app.lab.evaluation.sources.transformers_source import TransformersLogitsSource

A, B, C, SPACE = (ALPHABET.index(char) for char in ALPHABET)


def _request(context: str, continuation: str) -> Instance:
    return Instance(
        request_type="loglikelihood", doc={}, arguments=(context, continuation), idx=0
    )


def _score(
    source: CharSource, context: str, continuation: str
) -> tuple[float, bool]:
    [result] = LogitsSourceLM(source).loglikelihood([_request(context, continuation)])
    return result


@pytest.fixture(scope="module")
def model_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return _save_tiny_llama(tmp_path_factory.mktemp("tiny-llama"), seed=3)


@pytest.fixture
def llama(model_dir: Path) -> Iterator[TransformersLogitsSource]:
    created = TransformersLogitsSource(model_dir, "cpu")
    yield created
    created.close()


def test_loglikelihood_given_one_token_scores_it_with_the_row_before() -> None:
    # P(b | a) = 1/4; the greedy choice after a is a, so not greedy
    logprob, is_greedy = _score(CharSource(), "a", "b")
    assert logprob == pytest.approx(math.log(1 / 4))
    assert is_greedy is False


def test_loglikelihood_given_greedy_tokens_reports_greedy() -> None:
    # P(b | b) * P(b | b) = 1/2 * 1/2, and b is the argmax after b
    logprob, is_greedy = _score(CharSource(), "b", "bb")
    assert logprob == pytest.approx(math.log(1 / 4))
    assert is_greedy is True


def test_loglikelihood_given_trailing_space_moves_it_to_the_continuation() -> None:
    # "a " + "b" is scored as "a" + " b": P(' ' | a) * P(b | ' ') = 1/8 * 1/8
    logprob, is_greedy = _score(CharSource(), "a ", "b")
    assert logprob == pytest.approx(math.log(1 / 64))
    assert is_greedy is False


def test_loglikelihood_given_several_requests_keeps_their_order() -> None:
    lm = LogitsSourceLM(CharSource())
    results = lm.loglikelihood([_request("b", "bb"), _request("a", "b")])
    assert [r[1] for r in results] == [True, False]
    assert results[0][0] == pytest.approx(math.log(1 / 4))
    assert results[1][0] == pytest.approx(math.log(1 / 4))


def test_loglikelihood_given_a_long_input_keeps_the_last_max_length_tokens() -> None:
    # "cab" + "c": the model sees only [a, b]; P(c | b) = 1/4
    source = CharSource(max_length=2)
    logprob, _ = _score(source, "cab", "c")
    assert source.calls == [[A, B]]
    assert logprob == pytest.approx(math.log(1 / 4))


def test_loglikelihood_given_a_continuation_longer_than_the_window_raises() -> None:
    with pytest.raises(DomainError) as error:
        _score(CharSource(max_length=2), "a", "abc")
    assert error.value.code == "benchmark_input_too_long"


def test_loglikelihood_given_empty_context_and_no_start_token_uses_the_first_token() -> (
    None
):
    # "ab" alone: a becomes the context, b is scored with P(b | a) = 1/4
    source = CharSource()
    logprob, is_greedy = _score(source, "", "ab")
    assert source.calls == [[A]]
    assert logprob == pytest.approx(math.log(1 / 4))
    assert is_greedy is False


def test_loglikelihood_given_empty_context_uses_the_start_token() -> None:
    # start token ' ': P(a | ' ') * P(b | a) = 1/2 * 1/4
    source = CharSource(start_token_id=SPACE)
    logprob, is_greedy = _score(source, "", "ab")
    assert source.calls == [[SPACE, A]]
    assert logprob == pytest.approx(math.log(1 / 8))
    assert is_greedy is False


def test_loglikelihood_given_start_token_equal_to_first_token_does_not_repeat_it() -> (
    None
):
    source = CharSource(start_token_id=A)
    logprob, _ = _score(source, "", "ab")
    assert source.calls == [[A]]
    assert logprob == pytest.approx(math.log(1 / 4))


def test_loglikelihood_given_empty_continuation_is_zero_and_greedy() -> None:
    assert _score(CharSource(), "a", "") == (0.0, True)


def test_loglikelihood_rolling_raises_not_implemented() -> None:
    with pytest.raises(NotImplementedError):
        LogitsSourceLM(CharSource()).loglikelihood_rolling([_request("", "ab")])


def test_generate_until_raises_not_implemented() -> None:
    with pytest.raises(NotImplementedError):
        LogitsSourceLM(CharSource()).generate_until([_request("ab", "")])


@pytest.fixture(params=["fake", "transformers"])
def any_source(
    request: pytest.FixtureRequest, model_dir: Path
) -> Iterator[tuple[TextLogitsSource, str, int]]:
    if request.param == "fake":
        yield CharSource(), "ab ca", len(ALPHABET)
        return
    created = TransformersLogitsSource(model_dir, "cpu")
    yield created, "the cat sat", len(WORDS)
    created.close()


def test_text_source_protocol_given_any_source_behaves_alike(
    any_source: tuple[TextLogitsSource, str, int],
) -> None:
    source, text, vocab = any_source
    ids = source.encode(text)
    assert ids and all(isinstance(i, int) and 0 <= i < vocab for i in ids)
    assert source.logits(ids).shape == (len(ids), vocab)
    assert isinstance(source.max_length, int) and source.max_length > 0
    start = source.start_token_id
    assert start is None or 0 <= start < vocab


def test_loglikelihood_given_tiny_llama_matches_its_forward_pass(
    llama: TransformersLogitsSource, model_dir: Path
) -> None:
    # "the cat" + " sat on" = [2, 3 | 4, 5]; 4 is scored by row 1, 5 by row 2
    [(logprob, is_greedy)] = LogitsSourceLM(llama).loglikelihood(
        [_request("the cat", " sat on")]
    )
    model = LlamaForCausalLM.from_pretrained(model_dir)
    with torch.inference_mode():
        rows = torch.log_softmax(model(torch.tensor([[2, 3, 4]])).logits[0], dim=-1)
    expected = float(rows[1, 4] + rows[2, 5])
    assert logprob == pytest.approx(expected, abs=1e-4)
    greedy = bool(rows[1].argmax() == 4 and rows[2].argmax() == 5)
    assert is_greedy is greedy
    assert np.isfinite(logprob)
