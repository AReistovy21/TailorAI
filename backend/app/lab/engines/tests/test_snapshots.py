"""P1.10: capability snapshots stored as JSON in the data directory."""

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from app.lab.engines.capabilities import DEFAULT_MEMORY_OVERHEAD_BYTES
from app.lab.engines.snapshots import (
    InvalidDeclarationError,
    SnapshotStore,
    SnapshotStoreError,
    capabilities_hash,
    parse_declaration,
)

T1 = datetime(2026, 11, 18, 10, 0, tzinfo=UTC)
T2 = datetime(2026, 11, 18, 11, 0, tzinfo=UTC)

DECLARATION = {
    "weightFormats": ["fp8", "Q4_K_M"],
    "kvCacheTypes": ["q8_0", "f16"],
    "minGpuArch": {"fp8": [8, 9]},
    "maxTokenProbabilities": 20,
    "supportsToolCalls": False,
}
# sha256 of the canonical JSON (sorted keys and lists, no spaces, overhead filled in):
# {"kvCacheTypes":["f16","q8_0"],"maxTokenProbabilities":20,
#  "memoryOverheadBytes":1073741824,"minGpuArch":{"fp8":[8,9]},
#  "supportsToolCalls":false,"weightFormats":["Q4_K_M","fp8"]}
EXPECTED_HASH = "3a492fa297f36176e81bd508ad879d066a651c940e9306512dfb9a573595a5b7"


def test_parse_declaration_given_valid_json_returns_capabilities() -> None:
    result = parse_declaration(DECLARATION)

    assert result.weight_formats == frozenset({"fp8", "Q4_K_M"})
    assert result.kv_cache_types == frozenset({"q8_0", "f16"})
    assert result.min_gpu_arch == {"fp8": (8, 9)}
    assert result.max_token_probabilities == 20
    assert result.supports_tool_calls is False
    assert result.memory_overhead_bytes == DEFAULT_MEMORY_OVERHEAD_BYTES


@pytest.mark.parametrize(
    "broken",
    [
        "not an object",
        {**DECLARATION, "weightFormats": []},
        {**DECLARATION, "weightFormats": "Q4_K_M"},
        {**DECLARATION, "weightFormats": [1]},
        {**DECLARATION, "maxTokenProbabilities": -1},
        {**DECLARATION, "maxTokenProbabilities": True},
        {**DECLARATION, "supportsToolCalls": "yes"},
        {**DECLARATION, "minGpuArch": {"fp8": [8]}},
        {**DECLARATION, "minGpuArch": {"gguf": [8, 0]}},
        {**DECLARATION, "memoryOverheadBytes": -5},
        {**DECLARATION, "surprise": 1},
        {k: v for k, v in DECLARATION.items() if k != "kvCacheTypes"},
    ],
)
def test_parse_declaration_given_malformed_input_raises(broken: object) -> None:
    with pytest.raises(InvalidDeclarationError):
        parse_declaration(broken)


def test_capabilities_hash_given_known_declaration_matches_the_canonical_digest() -> (
    None
):
    assert capabilities_hash(parse_declaration(DECLARATION)) == EXPECTED_HASH


def test_capabilities_hash_given_reordered_lists_is_the_same() -> None:
    reordered = {**DECLARATION, "weightFormats": ["Q4_K_M", "fp8"]}

    assert capabilities_hash(parse_declaration(reordered)) == EXPECTED_HASH


def test_capabilities_hash_given_one_changed_field_differs() -> None:
    changed = {**DECLARATION, "supportsToolCalls": True}

    assert capabilities_hash(parse_declaration(changed)) != EXPECTED_HASH


def test_parse_declaration_given_cuda_graphs_flag_reads_it() -> None:
    assert parse_declaration(DECLARATION).cuda_graphs is False
    assert parse_declaration({**DECLARATION, "cudaGraphs": True}).cuda_graphs is True


def test_parse_declaration_given_non_bool_cuda_graphs_raises() -> None:
    with pytest.raises(InvalidDeclarationError):
        parse_declaration({**DECLARATION, "cudaGraphs": "yes"})


def test_capabilities_hash_given_cuda_graphs_true_differs() -> None:
    graphs = {**DECLARATION, "cudaGraphs": True}

    assert capabilities_hash(parse_declaration(graphs)) != EXPECTED_HASH


def test_record_given_valid_declaration_stores_a_snapshot_with_date_and_hash(
    tmp_path: Path,
) -> None:
    store = SnapshotStore(tmp_path)

    snapshot = store.record("llama.cpp", "b4000", DECLARATION, now=T1)

    assert (snapshot.engine, snapshot.version) == ("llama.cpp", "b4000")
    assert snapshot.detected_at == T1
    assert snapshot.sha256 == EXPECTED_HASH
    assert store.latest("llama.cpp", "b4000") == snapshot


def test_record_given_a_new_store_instance_reads_what_was_written(
    tmp_path: Path,
) -> None:
    written = SnapshotStore(tmp_path).record("llama.cpp", "b4000", DECLARATION, now=T1)

    assert SnapshotStore(tmp_path).latest("llama.cpp", "b4000") == written


def test_record_given_two_detections_keeps_both_and_latest_is_the_newer(
    tmp_path: Path,
) -> None:
    store = SnapshotStore(tmp_path)
    store.record("llama.cpp", "b4000", DECLARATION, now=T1)
    newer = store.record(
        "llama.cpp", "b4000", {**DECLARATION, "supportsToolCalls": True}, now=T2
    )

    assert store.latest("llama.cpp", "b4000") == newer
    assert [s.detected_at for s in store.history("llama.cpp", "b4000")] == [T1, T2]


def test_record_given_malformed_declaration_raises_and_keeps_the_last_valid_one(
    tmp_path: Path,
) -> None:
    store = SnapshotStore(tmp_path)
    good = store.record("llama.cpp", "b4000", DECLARATION, now=T1)

    with pytest.raises(InvalidDeclarationError):
        store.record("llama.cpp", "b4000", {"weightFormats": []}, now=T2)

    assert store.latest("llama.cpp", "b4000") == good
    assert store.history("llama.cpp", "b4000") == [good]


def test_latest_given_unknown_engine_returns_none_and_history_is_empty(
    tmp_path: Path,
) -> None:
    store = SnapshotStore(tmp_path)

    assert store.latest("vllm", "0.6") is None
    assert store.history("vllm", "0.6") == []


def test_record_given_two_engines_keeps_them_apart(tmp_path: Path) -> None:
    store = SnapshotStore(tmp_path)
    store.record("llama.cpp", "b4000", DECLARATION, now=T1)
    other = store.record(
        "vllm",
        "0.6",
        {**DECLARATION, "weightFormats": ["awq"], "minGpuArch": {}},
        now=T1,
    )

    assert store.latest("vllm", "0.6") == other
    assert len(store.history("llama.cpp", "b4000")) == 1


def test_record_given_a_corrupt_file_raises_store_error_and_does_not_overwrite_it(
    tmp_path: Path,
) -> None:
    path = tmp_path / "engine_snapshots.json"
    path.write_text("{not json", encoding="utf-8")
    store = SnapshotStore(tmp_path)

    with pytest.raises(SnapshotStoreError):
        store.record("llama.cpp", "b4000", DECLARATION, now=T1)

    assert path.read_text(encoding="utf-8") == "{not json"


def test_record_writes_one_json_file_in_the_data_directory(tmp_path: Path) -> None:
    SnapshotStore(tmp_path).record("llama.cpp", "b4000", DECLARATION, now=T1)

    files = sorted(p.name for p in tmp_path.iterdir())
    assert files == ["engine_snapshots.json"]  # no temp file left behind
    json.loads((tmp_path / "engine_snapshots.json").read_text(encoding="utf-8"))
