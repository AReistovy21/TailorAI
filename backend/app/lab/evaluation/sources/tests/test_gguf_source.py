"""P3.2d: a `LogitsSource` on a GGUF file, run by the real `llama-server`.

The model is the tiny random Llama of the Transformers source tests, written as an
f32 GGUF by `gguf_file` and quantized to f16 / q8_0 by the real `llama-quantize`.
The tests that start the server skip when env `LLAMA_SERVER_PATH` is missing.
"""

import os
import subprocess
from collections.abc import Iterator
from pathlib import Path

import numpy as np
import numpy.typing as npt
import pytest
import torch
from tokenizers import Tokenizer, models, pre_tokenizers
from transformers import LlamaConfig, LlamaForCausalLM, PreTrainedTokenizerFast

from app.core.errors import DomainError
from app.lab.engines.tests.pids import assert_gone
from app.lab.evaluation.metrics.compare import compare
from app.lab.evaluation.reference.builder import build_reference
from app.lab.evaluation.reference.parquet import Reference, read_reference
from app.lab.evaluation.reference.tokenizer import tokenizer_hash
from app.lab.evaluation.sources.gguf_source import GgufLogitsSource
from app.lab.evaluation.sources.tests.gguf_file import write_gguf
from app.lab.evaluation.sources.transformers_source import TransformersLogitsSource

ENV = "LLAMA_SERVER_PATH"
BINARY = os.environ.get(ENV)
needs_server = pytest.mark.skipif(
    not BINARY or not Path(BINARY).is_file(),
    reason=f"needs {ENV}: the llama-server binary of a llama.cpp build",
)
WORDS = ["<unk>", "<eos>", "the", "cat", "sat", "on", "mat", "a", "dog", "ran"]
TOKENS = [2, 3, 4, 5, 2, 6, 7, 8, 9, 5, 2, 3]


def _save_tiny_llama(path: Path, words: list[str], seed: int) -> Path:
    vocab = {word: index for index, word in enumerate(words)}
    tokenizer = Tokenizer(models.WordLevel(vocab, unk_token="<unk>"))
    tokenizer.pre_tokenizer = pre_tokenizers.WhitespaceSplit()
    PreTrainedTokenizerFast(  # type: ignore[no-untyped-call]  # transformers leaves __init__ untyped
        tokenizer_object=tokenizer, unk_token="<unk>", eos_token="<eos>"
    ).save_pretrained(path)
    torch.manual_seed(seed)  # the same random weights on every run
    config = LlamaConfig(
        vocab_size=len(words),
        hidden_size=32,
        intermediate_size=64,
        num_hidden_layers=2,
        num_attention_heads=2,
        num_key_value_heads=2,
        max_position_embeddings=64,
    )
    LlamaForCausalLM(config).save_pretrained(path, safe_serialization=True)
    return path


def _quantize(f32: Path, kind: str) -> Path:
    assert BINARY is not None
    tool = Path(BINARY).with_name(Path(BINARY).name.replace("server", "quantize"))
    if not tool.is_file():
        pytest.skip("needs llama-quantize next to llama-server")
    out = f32.with_name(f"model-{kind}.gguf")
    subprocess.run(
        [str(tool), str(f32), str(out), kind], capture_output=True, check=True
    )
    return out


def _log_softmax(logits: npt.NDArray[np.float32]) -> npt.NDArray[np.float64]:
    wide = logits.astype(np.float64)
    top = wide.max(axis=1, keepdims=True)
    return wide - top - np.log(np.exp(wide - top).sum(axis=1, keepdims=True))


@pytest.fixture(scope="module")
def model_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return _save_tiny_llama(tmp_path_factory.mktemp("tiny-llama"), WORDS, seed=3)


@pytest.fixture(scope="module")
def gguf(model_dir: Path) -> Path:
    return write_gguf(model_dir, model_dir.parent / "model-f32.gguf")


@pytest.fixture(scope="module")
def other_vocab_gguf(tmp_path_factory: pytest.TempPathFactory) -> Path:
    words = [*WORDS[:2], *reversed(WORDS[2:])]
    folder = _save_tiny_llama(tmp_path_factory.mktemp("other-vocab"), words, seed=3)
    return write_gguf(folder, folder.parent / "other.gguf")


@pytest.fixture(scope="module")
def reference(model_dir: Path, tmp_path_factory: pytest.TempPathFactory) -> Reference:
    path = tmp_path_factory.mktemp("ref") / "ref.parquet"
    source = TransformersLogitsSource(model_dir, "cpu", dtype="float32")
    try:
        build_reference(
            source, TOKENS, path, model_id="tiny", dataset_hash="d" * 64, k=4, window=6
        )
    finally:
        source.close()
    return read_reference(path)


@pytest.fixture
def source(gguf: Path) -> Iterator[GgufLogitsSource]:
    created = GgufLogitsSource(gguf, Path(BINARY or "missing"))
    yield created
    created.close()


def _code(error: pytest.ExceptionInfo[DomainError]) -> str:
    return error.value.code


# --- errors that need no server ---


def test_init_given_no_binary_raises_engine_unavailable(
    gguf: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(ENV, raising=False)
    with pytest.raises(DomainError) as error:
        GgufLogitsSource(gguf)
    assert _code(error) == "engine_unavailable"


def test_init_given_a_binary_path_that_is_not_a_file_raises_engine_unavailable(
    gguf: Path, tmp_path: Path
) -> None:
    with pytest.raises(DomainError) as error:
        GgufLogitsSource(gguf, tmp_path / "llama-server.exe")
    assert _code(error) == "engine_unavailable"
    assert str(tmp_path) not in error.value.message


def test_init_given_a_missing_file_raises_source_invalid_without_the_host_path(
    tmp_path: Path,
) -> None:
    with pytest.raises(DomainError) as error:
        GgufLogitsSource(tmp_path / "absent.gguf", tmp_path / "llama-server.exe")
    assert _code(error) == "source_invalid"
    assert str(tmp_path) not in error.value.message


def test_init_given_a_file_that_is_not_gguf_raises_source_invalid(
    tmp_path: Path,
) -> None:
    path = tmp_path / "model.gguf"
    path.write_text('{"not": "a gguf"}', encoding="utf-8")
    with pytest.raises(DomainError) as error:
        GgufLogitsSource(path, tmp_path / "llama-server.exe")
    assert _code(error) == "source_invalid"


def test_init_given_a_header_cut_short_raises_source_invalid(
    gguf: Path, tmp_path: Path
) -> None:
    path = tmp_path / "cut.gguf"
    path.write_bytes(gguf.read_bytes()[:200])  # inside the key/values
    with pytest.raises(DomainError) as error:
        GgufLogitsSource(path, tmp_path / "llama-server.exe")
    assert _code(error) == "source_invalid"


# --- with the real llama-server ---


@needs_server
def test_init_given_tensor_data_cut_short_raises_source_invalid(
    gguf: Path, tmp_path: Path
) -> None:
    path = tmp_path / "cut.gguf"
    data = gguf.read_bytes()
    path.write_bytes(data[: len(data) // 2])  # header intact, the server refuses it
    with pytest.raises(DomainError) as error:
        GgufLogitsSource(path, Path(BINARY or ""))
    assert _code(error) == "source_invalid"
    assert str(tmp_path) not in error.value.message


@needs_server
def test_tokenizer_hash_is_the_hash_of_the_transformers_vocabulary(
    source: GgufLogitsSource, model_dir: Path
) -> None:
    vocab = PreTrainedTokenizerFast.from_pretrained(model_dir).get_vocab()
    assert source.tokenizer_hash == tokenizer_hash(vocab)


@needs_server
def test_tokenizer_hash_given_another_vocabulary_differs(
    source: GgufLogitsSource, other_vocab_gguf: Path
) -> None:
    other = GgufLogitsSource(other_vocab_gguf, Path(BINARY or ""))
    try:
        assert other.tokenizer_hash != source.tokenizer_hash
    finally:
        other.close()


@needs_server
def test_logits_give_one_float32_row_per_token(source: GgufLogitsSource) -> None:
    logits = source.logits(TOKENS[:5])
    assert isinstance(logits, np.ndarray)
    assert logits.dtype == np.float32
    assert logits.shape == (5, len(WORDS))
    assert np.isfinite(logits).all()


@needs_server
def test_logits_match_the_transformers_forward_pass(
    source: GgufLogitsSource, model_dir: Path
) -> None:
    model = LlamaForCausalLM.from_pretrained(model_dir)
    with torch.inference_mode():
        expected = model(torch.tensor([TOKENS])).logits[0].float().numpy()
    # llama.cpp gives float32 log-probabilities (softmax then log), so both sides are
    # compared as log-softmax; measured max gap 3.0e-5 (float32 rounding of softmax
    # and of another matmul order), 1e-4 leaves room for other CPU kernels
    np.testing.assert_allclose(
        _log_softmax(source.logits(TOKENS)), _log_softmax(expected), atol=1e-4
    )


@needs_server
def test_logits_of_a_prefix_equal_the_first_rows_of_the_full_run(
    source: GgufLogitsSource,
) -> None:
    full = source.logits(TOKENS)
    np.testing.assert_allclose(source.logits(TOKENS[:4]), full[:4], atol=1e-5)


@needs_server
def test_dtype_is_not_set_so_the_compare_skips_the_dtype_check(
    source: GgufLogitsSource,
) -> None:
    assert getattr(source, "dtype", None) is None


@needs_server
def test_close_stops_the_server_process(gguf: Path) -> None:
    created = GgufLogitsSource(gguf, Path(BINARY or ""))
    assert created._tree is not None
    pid = created._tree.process.pid
    created.close()
    created.close()  # closing twice is harmless
    assert_gone([pid])


@needs_server
def test_logits_after_close_raises_source_closed(gguf: Path) -> None:
    created = GgufLogitsSource(gguf, Path(BINARY or ""))
    created.close()
    with pytest.raises(DomainError) as error:
        created.logits(TOKENS[:2])
    assert _code(error) == "source_closed"


@needs_server
def test_compare_given_the_f32_gguf_matches_the_transformers_reference(
    source: GgufLogitsSource, reference: Reference
) -> None:
    result = compare(reference, source, TOKENS)
    assert result.positions == len(TOKENS)
    # float32 rounding only: measured 2.3e-11 (k=4 lower bound), bound ~10x
    assert abs(result.kl.mean) < 3e-10
    assert result.top1_agreement == 1.0


@needs_server
@pytest.mark.parametrize(
    ("kind", "kl_max"),
    # measured KL mean (k=4 lower bound) on this model: F16 2.6e-10, Q8_0 2.5e-7;
    # bounds ~10x the measured value (a tiny random Llama has near-flat rows)
    [("F16", 3e-9), ("Q8_0", 3e-6)],
)
def test_compare_given_a_quantized_gguf_has_a_small_positive_kl(
    gguf: Path, reference: Reference, kind: str, kl_max: float
) -> None:
    quantized = GgufLogitsSource(_quantize(gguf, kind), Path(BINARY or ""))
    try:
        result = compare(reference, quantized, TOKENS)
    finally:
        quantized.close()
    assert 0.0 < result.kl.mean < kl_max
    # one flip allowed: near-flat rows can swap their top two under rounding
    assert result.top1_agreement >= (len(TOKENS) - 1) / len(TOKENS)


@needs_server
def test_compare_given_another_vocabulary_raises_tokenizer_mismatch(
    other_vocab_gguf: Path, reference: Reference
) -> None:
    other = GgufLogitsSource(other_vocab_gguf, Path(BINARY or ""))
    try:
        with pytest.raises(DomainError) as error:
            compare(reference, other, TOKENS)
    finally:
        other.close()
    assert _code(error) == "tokenizer_mismatch"


def test_binary_given_none_reads_the_env_variable(
    gguf: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(ENV, str(tmp_path / "nowhere" / "llama-server.exe"))
    with pytest.raises(DomainError) as error:
        GgufLogitsSource(gguf)
    assert _code(error) == "engine_unavailable"
    assert str(tmp_path) not in error.value.message
