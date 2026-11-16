"""Test factory: writes a small Fit snapshot DuckDB file, as the sync job would."""

from pathlib import Path

import duckdb

SCHEMA = """
CREATE TABLE models (model_id VARCHAR PRIMARY KEY, name VARCHAR, license VARCHAR,
    tool_calling BOOLEAN, engine VARCHAR, kv_cache_bytes_per_token BIGINT);
CREATE TABLE model_quantizations (model_id VARCHAR, quantization VARCHAR,
    weights_gb DOUBLE);
CREATE TABLE gpus (gpu_id VARCHAR PRIMARY KEY, name VARCHAR, vram_gb DOUBLE);
CREATE TABLE price_list (gpu_id VARCHAR, gpu_count INTEGER, provider VARCHAR,
    hourly_price DECIMAL(12, 4), currency VARCHAR);
"""

# 128 KiB of KV cache per token.
MODELS = [
    ("m-small", "Small 8B", "apache-2.0", True, "vllm", 131072),
    ("m-big", "Big 70B", "apache-2.0", True, "vllm", 131072),
    ("m-llama", "Llama 8B", "llama", True, "vllm", 131072),
]
QUANTIZATIONS = [
    ("m-small", "fp16", 14.0),
    ("m-small", "int4", 4.0),
    ("m-big", "fp16", 140.0),
    ("m-llama", "int4", 4.0),
]
GPUS = [("l4", "NVIDIA L4", 24.0)]
PRICE_LIST = [
    ("l4", 1, "acme", "0.8000", "USD"),
    ("l4", 1, "other", "0.9000", "USD"),
    ("l4", 2, "acme", "1.6000", "USD"),
]


def write_snapshot(path: Path) -> Path:
    """Write a small catalog snapshot, as the sync job would."""
    with duckdb.connect(str(path)) as connection:
        connection.execute(SCHEMA)
        connection.executemany("INSERT INTO models VALUES (?, ?, ?, ?, ?, ?)", MODELS)
        connection.executemany(
            "INSERT INTO model_quantizations VALUES (?, ?, ?)", QUANTIZATIONS
        )
        connection.executemany("INSERT INTO gpus VALUES (?, ?, ?)", GPUS)
        connection.executemany(
            "INSERT INTO price_list VALUES (?, ?, ?, ?, ?)", PRICE_LIST
        )
    return path
