"""Values the connector hands to the Snapshot Synchronization Job."""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ModelMetadata:
    """KV Cache parameters and repository metadata of one shortlisted model."""

    model_id: str
    num_hidden_layers: int
    num_key_value_heads: int
    head_dim: int
    max_position_embeddings: int
    weights_bytes: int
    license: str | None
    gated: bool
    supports_tool_calling: bool
    tokenizer_class: str | None
    tokenizer_model_max_length: int | None


@dataclass(frozen=True)
class SyncFailure:
    """One model that could not be read; the others still proceed."""

    model_id: str
    code: str
    message: str


@dataclass(frozen=True)
class SyncResult:
    models: list[ModelMetadata] = field(default_factory=list)
    failures: list[SyncFailure] = field(default_factory=list)
