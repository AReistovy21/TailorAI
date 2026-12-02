"""Read the vocabulary from the header of a GGUF file (no tensor data, no `gguf-py`).

Layout (GGUF v2/v3, little endian): magic `GGUF`, u32 version, u64 tensor count,
u64 key/value count, then each key/value as a string key, a u32 type and the value.
"""

import struct
from pathlib import Path
from typing import BinaryIO

from app.core.errors import DomainError

_MAGIC = b"GGUF"
_VERSIONS = (2, 3)  # v1 used 32-bit lengths and is gone from llama.cpp
_STRING, _ARRAY = 8, 9
_SCALARS = {
    0: "<B",
    1: "<b",
    2: "<H",
    3: "<h",
    4: "<I",
    5: "<i",
    6: "<f",
    7: "<?",
    10: "<Q",
    11: "<q",
    12: "<d",
}
TOKENS_KEY = "tokenizer.ggml.tokens"


def _invalid(why: str) -> DomainError:
    return DomainError("source_invalid", f"The file is not a valid GGUF model: {why}.")


class _Reader:
    def __init__(self, stream: BinaryIO) -> None:
        self._stream = stream

    def take(self, size: int) -> bytes:
        data = self._stream.read(size)
        if len(data) != size:
            raise _invalid("the header is cut short")
        return data

    def unpack(self, fmt: str) -> int:
        value: int = struct.unpack(fmt, self.take(struct.calcsize(fmt)))[0]
        return value

    def string(self) -> str:
        try:
            return self.take(self.unpack("<Q")).decode()
        except UnicodeDecodeError as exc:
            raise _invalid("a string is not UTF-8") from exc

    def skip(self, kind: int) -> None:
        if kind == _STRING:
            self._stream.seek(self.unpack("<Q"), 1)
        elif kind == _ARRAY:
            item, count = self.unpack("<I"), self.unpack("<Q")
            if item in _SCALARS:
                self._stream.seek(count * struct.calcsize(_SCALARS[item]), 1)
                return
            for _ in range(count):
                self.skip(item)
        elif kind in _SCALARS:
            self.take(struct.calcsize(_SCALARS[kind]))
        else:
            raise _invalid(f"unknown value type {kind}")


def read_tokens(path: Path) -> list[str]:
    """`tokenizer.ggml.tokens` of the GGUF at `path`: the token text of every id."""
    try:
        with path.open("rb") as stream:
            return _read_tokens(_Reader(stream))
    except OSError as exc:
        raise DomainError("source_invalid", "The GGUF file cannot be read.") from exc


def _read_tokens(reader: _Reader) -> list[str]:
    if reader.take(4) != _MAGIC:
        raise _invalid("it does not start with GGUF")
    if reader.unpack("<I") not in _VERSIONS:
        raise _invalid("unsupported GGUF version")
    reader.unpack("<Q")  # tensor count
    for _ in range(reader.unpack("<Q")):
        key, kind = reader.string(), reader.unpack("<I")
        if key != TOKENS_KEY:
            reader.skip(kind)
            continue
        if kind != _ARRAY or reader.unpack("<I") != _STRING:
            raise _invalid("the token list is not a list of strings")
        return [reader.string() for _ in range(reader.unpack("<Q"))]
    raise _invalid("it has no tokenizer vocabulary")
