"""P1.21: POST /api/lab/generate on a downloaded model folder, end to end.

Transformers runs for real on a tiny random GPT-2 built in a temp folder (CPU, no
network); vLLM is played by the fake `vllm serve` of the engine tests.
"""

import sys
import time
from collections.abc import Iterator
from pathlib import Path

import pytest
import torch
from flask import Flask
from flask.testing import FlaskClient
from tokenizers import Tokenizer, models, pre_tokenizers
from transformers import GPT2Config, GPT2LMHeadModel, PreTrainedTokenizerFast

from app.lab.downloads.domain import DownloadRecord
from app.lab.downloads.store import DownloadStore
from app.lab.engines.adapters import transformers as transformers_adapter
from app.lab.engines.adapters import vllm as vllm_adapter
from app.lab.engines.capabilities import EngineCapabilities, EngineSpec
from app.lab.engines.contract import InferenceEngine
from app.lab.engines.registry import EngineRegistry
from conftest import Login, LoginFactory

URL = "/api/lab/generate"
FAKE_VLLM = Path(__file__).parents[2] / "engines" / "tests" / "fake_vllm_server.py"
WORDS = ["<unk>", "<eos>", "the", "cat", "sat", "on", "mat"]
MANIFEST = "a" * 64


def _save_tiny_gpt2(path: Path) -> None:
    tokenizer = Tokenizer(
        models.WordLevel({w: i for i, w in enumerate(WORDS)}, unk_token="<unk>")
    )
    tokenizer.pre_tokenizer = pre_tokenizers.WhitespaceSplit()
    fast = PreTrainedTokenizerFast(  # type: ignore[no-untyped-call]  # transformers leaves __init__ untyped
        tokenizer_object=tokenizer, unk_token="<unk>", eos_token="<eos>"
    )
    fast.save_pretrained(path)
    torch.manual_seed(6)
    config = GPT2Config(
        vocab_size=len(fast), n_positions=64, n_embd=16, n_layer=1, n_head=2
    )
    GPT2LMHeadModel(config).save_pretrained(path, safe_serialization=True)


@pytest.fixture
def owner(login: LoginFactory) -> Login:
    return login()


@pytest.fixture
def data_dir(
    app: Flask, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[Path]:
    _save_tiny_gpt2(tmp_path / "models" / "org" / "tiny")
    gguf = tmp_path / "models" / "org" / "tiny" / "m.gguf"
    gguf.write_bytes(b"x" * 10)
    app.extensions["lab_data_dir"] = tmp_path
    registry = EngineRegistry()
    transformers_adapter.register(registry)
    monkeypatch.setattr(
        vllm_adapter, "find_binary", lambda: [sys.executable, str(FAKE_VLLM)]
    )
    vllm_adapter.register(registry)
    file_caps = EngineCapabilities(frozenset({"Q4_K_M"}), frozenset(), {}, 0, False)
    registry.register(EngineSpec("filer", "1", file_caps))
    registry.register_factory("filer", lambda model, context: _never(model))
    app.extensions["lab_engines"] = registry
    yield tmp_path
    time.sleep(0.3)  # let a job end before the database goes away


def _never(model: str) -> InferenceEngine:
    raise AssertionError("a file engine must never be started on a folder")


def _finished(data_dir: Path, owner: Login, *, done: bool = True) -> None:
    DownloadStore(data_dir).write(
        DownloadRecord(
            job_id="00000000-0000-0000-0000-0000000000aa",
            owner_id=str(owner.user_id),
            model_id="org/tiny",
            file_name="",
            size_bytes=4096,
            sha256=MANIFEST if done else None,
            kind="folder",
        )
    )


def _post(
    client: FlaskClient, owner: Login, **body: object
) -> tuple[int, dict[str, object]]:
    payload = {"engine": "transformers", "modelFile": "org/tiny", "prompt": "the cat"}
    response = client.post(
        URL, json={**payload, "maxTokens": 3, **body}, headers=owner.headers
    )
    return response.status_code, response.get_json()


def _final_stream(client: FlaskClient, job_id: str) -> str:
    deadline = time.monotonic() + 60
    stream = ""
    while time.monotonic() < deadline:
        stream = client.get(f"/api/lab/jobs/{job_id}/stream").get_data(as_text=True)
        if "event: done" in stream or "event: error" in stream:
            return stream
        time.sleep(0.1)
    raise AssertionError("generation did not finish")


@pytest.mark.parametrize("engine", ["transformers", "vllm"])
def test_generate_given_a_finished_folder_streams_tokens_and_succeeds(
    client: FlaskClient, owner: Login, data_dir: Path, engine: str
) -> None:
    _finished(data_dir, owner)

    status, job = _post(client, owner, engine=engine)

    assert status == 202
    stream = _final_stream(client, str(job["id"]))
    assert "event: done" in stream, stream[-500:]
    assert "tokensPerSecond" in stream


def test_generate_given_a_folder_not_finished_returns_404(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    _finished(data_dir, owner, done=False)

    status, body = _post(client, owner)

    assert status == 404
    assert body["detail"]["code"] == "model_file_not_found"  # type: ignore[index]


def test_generate_given_a_folder_with_no_record_returns_404(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    status, body = _post(client, owner)

    assert status == 404
    assert body["detail"]["code"] == "model_file_not_found"  # type: ignore[index]


def test_generate_given_another_users_folder_returns_404(
    client: FlaskClient, login: LoginFactory, data_dir: Path
) -> None:
    _finished(data_dir, login())
    other = login()  # a second user takes over the same client

    status, body = _post(client, other)

    assert status == 404
    assert body["detail"]["code"] == "model_file_not_found"  # type: ignore[index]


def test_generate_given_a_folder_for_a_file_engine_returns_422(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    _finished(data_dir, owner)

    status, body = _post(client, owner, engine="filer")

    assert status == 422
    assert body["detail"]["code"] == "invalid_model_kind"  # type: ignore[index]


def test_generate_given_a_single_file_for_a_folder_engine_returns_422(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    status, body = _post(client, owner, modelFile="org/tiny/m.gguf")

    assert status == 422
    assert body["detail"]["code"] == "invalid_model_kind"  # type: ignore[index]


def test_generate_given_an_unsafe_folder_returns_422(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    status, body = _post(client, owner, modelFile="../tiny")

    assert status == 422
    assert body["detail"]["code"] == "invalid_model_file"  # type: ignore[index]


def test_generate_given_only_a_file_record_of_the_same_model_returns_404(
    client: FlaskClient, owner: Login, data_dir: Path
) -> None:
    DownloadStore(data_dir).write(
        DownloadRecord(
            job_id="00000000-0000-0000-0000-0000000000bb",
            owner_id=str(owner.user_id),
            model_id="org/tiny",
            file_name="model.safetensors",
            size_bytes=4096,
            sha256=MANIFEST,
            kind="file",
        )
    )

    status, body = _post(client, owner)

    assert status == 404
    assert body["detail"]["code"] == "model_file_not_found"  # type: ignore[index]
