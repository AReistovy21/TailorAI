"""API shapes of the Fit recommend-preview (Step 1 VRAM filter)."""

from pydantic import ConfigDict, Field

from app.core.schemas import ApiModel


class RecommendPreviewRequest(ApiModel):
    """Minimal parameters of one department."""

    model_config = ConfigDict(extra="forbid")

    department_name: str = Field(min_length=1, max_length=100)
    users: int = Field(ge=1)
    license_type: str = Field(min_length=1)
    tool_calling_required: bool
    context_length_tokens: int = Field(ge=1)


class RecommendedConfiguration(ApiModel):
    """One model + quantization + GPU combination that fits in VRAM."""

    model_id: str
    model_name: str
    quantization: str
    gpu_id: str
    gpu_name: str
    gpu_count: int
    vram_required_gb: float
    vram_total_gb: float
    margin_gb: float
    u_sim: int


class RecommendPreviewRead(ApiModel):
    """A page of compatible configurations and the snapshot they come from."""

    items: list[RecommendedConfiguration]
    total: int
    snapshot_hash: str
