"""Write a tiny Llama safetensors folder as an f32 GGUF file, for the GGUF source tests.

The real `convert_hf_to_gguf.py` refuses the toy word-level tokenizer (it falls into
the SentencePiece path, then would refuse an unknown BPE pre-tokenizer), and `gguf-py`
is not a dependency, so this writes the GGUF v3 layout by hand: a header of typed
key/values, the tensor infos, then the aligned f32 data. llama-server loading the file
and giving the Transformers logits is the proof the layout is right.
"""

import struct
from pathlib import Path

import numpy as np
import numpy.typing as npt
from safetensors.numpy import load_file
from transformers import LlamaConfig, PreTrainedTokenizerFast

ALIGNMENT = 32
_U32, _I32, _F32, _BOOL, _STRING, _ARRAY = 4, 5, 6, 7, 8, 9
_GGML_F32 = 0
_TOKEN_NORMAL, _TOKEN_UNKNOWN, _TOKEN_CONTROL = 1, 2, 3


def _string(text: str) -> bytes:
    raw = text.encode()
    return struct.pack("<Q", len(raw)) + raw


def _value(kind: int, value: object) -> bytes:
    if kind == _STRING:
        assert isinstance(value, str)
        return _string(value)
    fmt = {_U32: "<I", _I32: "<i", _F32: "<f", _BOOL: "<?"}[kind]
    return struct.pack(fmt, value)


def _kv(key: str, kind: int, value: object) -> bytes:
    return _string(key) + struct.pack("<I", kind) + _value(kind, value)


def _array(key: str, kind: int, values: list[object]) -> bytes:
    head = _string(key) + struct.pack("<IIQ", _ARRAY, kind, len(values))
    return head + b"".join(_value(kind, value) for value in values)


def _permute(weights: npt.NDArray[np.float32], heads: int) -> npt.NDArray[np.float32]:
    """HF rotates RoPE halves, llama.cpp pairs: reorder q/k rows as the converter."""
    shape = weights.shape
    split = weights.reshape(heads, 2, shape[0] // heads // 2, *shape[1:])
    return split.swapaxes(1, 2).reshape(shape)


def _tensors(folder: Path, config: LlamaConfig) -> dict[str, npt.NDArray[np.float32]]:
    hf = {
        k: v.astype(np.float32)
        for k, v in load_file(folder / "model.safetensors").items()
    }
    out = {
        "token_embd.weight": hf["model.embed_tokens.weight"],
        "output_norm.weight": hf["model.norm.weight"],
        "output.weight": hf["lm_head.weight"],
    }
    names = {
        "input_layernorm": "attn_norm",
        "self_attn.q_proj": "attn_q",
        "self_attn.k_proj": "attn_k",
        "self_attn.v_proj": "attn_v",
        "self_attn.o_proj": "attn_output",
        "post_attention_layernorm": "ffn_norm",
        "mlp.gate_proj": "ffn_gate",
        "mlp.up_proj": "ffn_up",
        "mlp.down_proj": "ffn_down",
    }
    for layer in range(config.num_hidden_layers):
        for hf_name, gguf_name in names.items():
            tensor = hf[f"model.layers.{layer}.{hf_name}.weight"]
            if gguf_name == "attn_q":
                tensor = _permute(tensor, config.num_attention_heads)
            if gguf_name == "attn_k":
                tensor = _permute(tensor, config.num_key_value_heads or 0)
            out[f"blk.{layer}.{gguf_name}.weight"] = tensor
    return out


def write_gguf(folder: Path, path: Path) -> Path:
    """The Llama in `folder` (safetensors + tokenizer) as an f32 GGUF at `path`."""
    config = LlamaConfig.from_pretrained(folder)
    tokenizer = PreTrainedTokenizerFast.from_pretrained(folder)
    vocab = sorted(tokenizer.get_vocab().items(), key=lambda pair: pair[1])
    tokens: list[object] = [token for token, _ in vocab]
    special = {
        tokenizer.eos_token_id: _TOKEN_CONTROL,
        tokenizer.unk_token_id: _TOKEN_UNKNOWN,
    }
    types: list[object] = [
        special.get(index, _TOKEN_NORMAL) for index in range(len(tokens))
    ]
    arch = "llama"
    assert config.rope_parameters is not None  # LlamaConfig fills it
    rope_theta = config.rope_parameters["rope_theta"]
    kvs = [
        _kv("general.architecture", _STRING, arch),
        _kv("general.alignment", _U32, ALIGNMENT),
        _kv("general.file_type", _U32, 0),  # LLAMA_FTYPE_ALL_F32
        _kv(f"{arch}.context_length", _U32, config.max_position_embeddings),
        _kv(f"{arch}.embedding_length", _U32, config.hidden_size),
        _kv(f"{arch}.block_count", _U32, config.num_hidden_layers),
        _kv(f"{arch}.feed_forward_length", _U32, config.intermediate_size),
        _kv(f"{arch}.attention.head_count", _U32, config.num_attention_heads),
        _kv(f"{arch}.attention.head_count_kv", _U32, config.num_key_value_heads),
        _kv(f"{arch}.attention.layer_norm_rms_epsilon", _F32, config.rms_norm_eps),
        _kv(f"{arch}.rope.freq_base", _F32, rope_theta),
        _kv("tokenizer.ggml.model", _STRING, "llama"),
        _array("tokenizer.ggml.tokens", _STRING, tokens),
        _array("tokenizer.ggml.scores", _F32, [0.0] * len(tokens)),
        _array("tokenizer.ggml.token_type", _I32, types),
        _kv("tokenizer.ggml.unknown_token_id", _U32, tokenizer.unk_token_id),
        _kv("tokenizer.ggml.eos_token_id", _U32, tokenizer.eos_token_id),
        _kv("tokenizer.ggml.add_bos_token", _BOOL, False),
    ]
    tensors = _tensors(folder, config)
    infos, blobs, offset = [], [], 0
    for name, tensor in tensors.items():
        dims = tensor.shape[::-1]  # GGUF lists the fastest dimension first
        infos.append(
            _string(name)
            + struct.pack(f"<I{len(dims)}Q", len(dims), *dims)
            + struct.pack("<IQ", _GGML_F32, offset)
        )
        data = np.ascontiguousarray(tensor).tobytes()
        data += b"\0" * (-len(data) % ALIGNMENT)
        blobs.append(data)
        offset += len(data)
    header = b"GGUF" + struct.pack("<IQQ", 3, len(tensors), len(kvs))
    head = header + b"".join(kvs) + b"".join(infos)
    head += b"\0" * (-len(head) % ALIGNMENT)
    path.write_bytes(head + b"".join(blobs))
    return path
