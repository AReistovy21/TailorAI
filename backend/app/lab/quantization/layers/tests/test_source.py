"""P5.2: the transformers adapter on a tiny random model (skipped without torch)."""

from collections.abc import Callable
from pathlib import Path

import pytest

from app.core.errors import ConflictError
from app.lab.quantization.layers.contribution import layer_contribution
from app.lab.quantization.layers.source import (
    TransformersHiddenStateSource,
    find_decoder_blocks,
    weights_size_bytes,
)

pytest.importorskip("torch")
pytest.importorskip("transformers")

import torch  # noqa: E402
import transformers  # noqa: E402
from torch import nn  # noqa: E402

TEXT = "hello world test model hello world again test"


class _StubJob:
    def log(self, line: str) -> None:
        pass

    def set_progress(
        self,
        percent: int,
        message: str | None = None,
        bytes_per_second: int | None = None,
        eta_seconds: int | None = None,
    ) -> None:
        pass

    def is_cancelled(self) -> bool:
        return False


def _tiny_llama(tmp_path: Path) -> Path:
    from tokenizers import Tokenizer
    from tokenizers.models import WordLevel
    from tokenizers.pre_tokenizers import Whitespace

    vocab = {"<unk>": 0, "hello": 1, "world": 2, "test": 3, "model": 4, "again": 5}
    tok = Tokenizer(WordLevel(vocab=vocab, unk_token="<unk>"))
    tok.pre_tokenizer = Whitespace()
    # transformers stub leaves the tokenizer __init__ untyped
    fast_tok = transformers.PreTrainedTokenizerFast(  # type: ignore[no-untyped-call]
        tokenizer_object=tok, unk_token="<unk>"
    )
    model_dir = tmp_path / "tiny_llama"
    model_dir.mkdir()
    fast_tok.save_pretrained(str(model_dir))
    torch.manual_seed(0)
    config = transformers.LlamaConfig(
        vocab_size=64,
        hidden_size=16,
        intermediate_size=32,
        num_hidden_layers=2,
        num_attention_heads=2,
        num_key_value_heads=2,
        max_position_embeddings=32,
    )
    model = transformers.LlamaForCausalLM(config)
    # an all-ones RMSNorm only rescales tokens and leaves cosines unchanged
    with torch.no_grad():
        model.model.norm.weight.uniform_(0.1, 3.0)
    model.save_pretrained(str(model_dir))
    return model_dir


def _manual_contributions(model_dir: Path, ids: torch.Tensor) -> list[float]:
    """Same hook rule computed by hand on CPU, to compare with the adapter."""
    model = transformers.AutoModelForCausalLM.from_pretrained(
        str(model_dir), local_files_only=True
    )
    pairs: dict[int, tuple[torch.Tensor, torch.Tensor]] = {}

    def hook(idx: int) -> Callable[..., None]:
        def _hook(
            module: nn.Module,
            args: tuple[torch.Tensor, ...],
            kwargs: dict[str, torch.Tensor],
            output: torch.Tensor | tuple[torch.Tensor, ...],
        ) -> None:
            x = args[0] if args else kwargs["hidden_states"]
            y = output[0] if isinstance(output, tuple) else output
            pairs[idx] = (x, y)

        return _hook

    handles = [
        block.register_forward_hook(hook(i), with_kwargs=True)
        for i, block in enumerate(model.model.layers)
    ]
    with torch.no_grad():
        out = model(input_ids=ids, output_hidden_states=True)
    for handle in handles:
        handle.remove()
    values = [
        layer_contribution(
            pairs[i][0].double().reshape(-1, 16).numpy(),
            pairs[i][1].double().reshape(-1, 16).numpy(),
        )
        for i in range(len(pairs))
    ]
    # the old rule: consecutive output_hidden_states, last one already normalised
    states = out.hidden_states
    old_last = layer_contribution(
        states[-2].double().reshape(-1, 16).numpy(),
        states[-1].double().reshape(-1, 16).numpy(),
    )
    return [*values, old_last]


def test_source_given_tiny_llama_returns_one_contribution_per_block(
    tmp_path: Path,
) -> None:
    model_dir = _tiny_llama(tmp_path)
    source = TransformersHiddenStateSource()

    first = source.collect(model_dir, TEXT, 6, _StubJob())  # type: ignore[arg-type]
    second = source.collect(model_dir, TEXT, 6, _StubJob())  # type: ignore[arg-type]

    assert first.tokens == 6
    assert [item.layer for item in first.layers] == [0, 1]
    assert all(0.0 <= item.contribution <= 2.0 for item in first.layers)
    assert all(item.expert_frequency is None for item in first.layers)
    assert [i.contribution for i in second.layers] == pytest.approx(
        [i.contribution for i in first.layers], abs=1e-6
    )

    ids = torch.tensor([[1, 2, 3, 4, 1, 2]])
    *manual, old_last = _manual_contributions(model_dir, ids)
    got = [item.contribution for item in first.layers]
    assert got == pytest.approx(manual, abs=1e-4)
    # the final norm never enters the last block's number
    assert abs(got[-1] - old_last) > 1e-3


def test_ensure_fits_given_weights_larger_than_free_memory_raises_409(
    tmp_path: Path,
) -> None:
    (tmp_path / "model.safetensors").write_bytes(b"x" * 100)
    (tmp_path / "model-00002.bin").write_bytes(b"x" * 50)
    (tmp_path / "config.json").write_text("{}", encoding="utf-8")
    assert weights_size_bytes(tmp_path) == 150

    source = TransformersHiddenStateSource(free_memory=lambda device: 149)
    with pytest.raises(ConflictError) as error:
        source.ensure_fits(tmp_path)
    assert error.value.code == "analysis_out_of_memory"

    TransformersHiddenStateSource(free_memory=lambda device: 150).ensure_fits(tmp_path)


def test_find_decoder_blocks_prefers_get_decoder_layers() -> None:
    class Decoder(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.layers = nn.ModuleList([nn.Linear(2, 2) for _ in range(3)])

    class WithDecoder(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.decoder = Decoder()

        def get_decoder(self) -> nn.Module:
            return self.decoder

    class WithModel(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.model = Decoder()

    assert len(find_decoder_blocks(WithDecoder())) == 3
    assert len(find_decoder_blocks(WithModel())) == 3
    with pytest.raises(ConflictError) as error:
        find_decoder_blocks(nn.Linear(2, 2))
    assert error.value.code == "analysis_unsupported"
