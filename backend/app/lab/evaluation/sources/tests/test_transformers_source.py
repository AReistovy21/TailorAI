"""P3.2b: a `LogitsSource` on a downloaded Transformers folder, with real torch.

The models are tiny random Llamas (2 layers) saved to a temp folder with a word-level
tokenizer built with the `tokenizers` library: no download, CPU unless marked CUDA.
"""

from collections.abc import Iterator
from pathlib import Path

import numpy as np
import pytest
import torch
from tokenizers import Tokenizer, models, pre_tokenizers
from transformers import LlamaConfig, LlamaForCausalLM, PreTrainedTokenizerFast

from app.core.errors import DomainError
from app.lab.evaluation.metrics.compare import compare
from app.lab.evaluation.reference.builder import build_reference
from app.lab.evaluation.reference.parquet import read_reference
from app.lab.evaluation.reference.tokenizer import tokenizer_hash
from app.lab.evaluation.sources.transformers_source import TransformersLogitsSource

WORDS = ["<unk>", "<eos>", "the", "cat", "sat", "on", "mat", "a", "dog", "ran"]
TOKENS = [2, 3, 4, 5, 2, 6, 7, 8, 9, 5, 2, 3]


def _save_tiny_llama(path: Path, seed: int, **sizes: int) -> Path:
    """`sizes` overrides the LlamaConfig sizes below (P3.2e needs wider layers)."""
    vocab = {word: index for index, word in enumerate(WORDS)}
    tokenizer = Tokenizer(models.WordLevel(vocab, unk_token="<unk>"))
    tokenizer.pre_tokenizer = pre_tokenizers.WhitespaceSplit()
    PreTrainedTokenizerFast(  # type: ignore[no-untyped-call]  # transformers leaves __init__ untyped
        tokenizer_object=tokenizer, unk_token="<unk>", eos_token="<eos>"
    ).save_pretrained(path)
    torch.manual_seed(seed)  # the same random weights on every run
    config = LlamaConfig(
        **{
            "vocab_size": len(WORDS),
            "hidden_size": 32,
            "intermediate_size": 64,
            "num_hidden_layers": 2,
            "num_attention_heads": 2,
            "num_key_value_heads": 2,
            "max_position_embeddings": 64,
        }
        | sizes
    )
    LlamaForCausalLM(config).save_pretrained(path, safe_serialization=True)
    return path


@pytest.fixture(scope="module")
def model_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return _save_tiny_llama(tmp_path_factory.mktemp("tiny-llama"), seed=3)


@pytest.fixture(scope="module")
def other_model_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return _save_tiny_llama(tmp_path_factory.mktemp("tiny-llama-other"), seed=4)


@pytest.fixture
def source(model_dir: Path) -> Iterator[TransformersLogitsSource]:
    created = TransformersLogitsSource(model_dir, "cpu")
    yield created
    created.close()


def test_tokenizer_hash_is_the_hash_of_the_folder_vocabulary(
    source: TransformersLogitsSource, model_dir: Path
) -> None:
    vocab = PreTrainedTokenizerFast.from_pretrained(model_dir).get_vocab()
    assert source.tokenizer_hash == tokenizer_hash(vocab)


def test_logits_give_one_float32_row_per_token(
    source: TransformersLogitsSource,
) -> None:
    logits = source.logits(TOKENS[:5])
    assert isinstance(logits, np.ndarray)
    assert logits.dtype == np.float32
    assert logits.shape == (5, len(WORDS))
    assert np.isfinite(logits).all()


def test_logits_are_the_model_forward_pass(
    source: TransformersLogitsSource, model_dir: Path
) -> None:
    model = LlamaForCausalLM.from_pretrained(model_dir)  # loads in eval mode
    with torch.inference_mode():
        expected = model(torch.tensor([TOKENS[:5]])).logits[0].float().numpy()
    np.testing.assert_allclose(source.logits(TOKENS[:5]), expected, atol=1e-5)


def test_logits_after_close_raises(model_dir: Path) -> None:
    created = TransformersLogitsSource(model_dir, "cpu")
    created.close()
    created.close()  # closing twice is harmless
    with pytest.raises(DomainError) as error:
        created.logits(TOKENS[:2])
    assert error.value.code == "source_closed"


def test_compare_given_the_same_model_is_perfect(
    source: TransformersLogitsSource, tmp_path: Path
) -> None:
    path = tmp_path / "ref.parquet"
    build_reference(
        source, TOKENS, path, model_id="tiny", dataset_hash="d" * 64, k=4, window=5
    )
    result = compare(read_reference(path), source, TOKENS)
    assert result.positions == len(TOKENS)
    assert result.kl.mean == pytest.approx(0.0, abs=1e-6)
    assert result.top1_agreement == 1.0
    assert np.isfinite(result.perplexity) and result.perplexity > 1.0


def test_compare_given_other_weights_has_a_positive_kl(
    source: TransformersLogitsSource, other_model_dir: Path, tmp_path: Path
) -> None:
    path = tmp_path / "ref.parquet"
    build_reference(
        source, TOKENS, path, model_id="tiny", dataset_hash="d" * 64, k=4, window=5
    )
    other = TransformersLogitsSource(other_model_dir, "cpu")
    try:
        result = compare(read_reference(path), other, TOKENS)
    finally:
        other.close()
    assert result.kl.mean > 1e-3


@pytest.mark.skipif(
    not torch.cuda.is_available(), reason="needs a CUDA GPU; run on a machine with one"
)
def test_logits_on_cuda_match_the_cpu_run(
    source: TransformersLogitsSource, model_dir: Path
) -> None:
    # float32 on both sides: the bfloat16 CUDA default is tested in test_source_policy
    on_gpu = TransformersLogitsSource(model_dir, "cuda", dtype="float32")
    try:
        gpu_logits = on_gpu.logits(TOKENS)
    finally:
        on_gpu.close()
    assert gpu_logits.dtype == np.float32
    np.testing.assert_allclose(gpu_logits, source.logits(TOKENS), atol=1e-3)


def test_encode_gives_the_folder_tokenizer_ids_without_special_tokens(
    source: TransformersLogitsSource,
) -> None:
    assert source.encode("the cat sat") == [2, 3, 4]


def test_max_length_is_the_model_context_window(
    source: TransformersLogitsSource,
) -> None:
    assert source.max_length == 64


def test_start_token_given_no_bos_is_the_eos_token(
    source: TransformersLogitsSource,
) -> None:
    assert source.start_token_id == WORDS.index("<eos>")
