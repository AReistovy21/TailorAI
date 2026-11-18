"""Which weights the first-start estimate assumes for a repository."""

from app.lab.catalog.domain import ModelRequirements, WeightFile
from app.lab.fit.weights import FileSize, Unquantized, WeightSizer


def choose_weights(requirements: ModelRequirements) -> tuple[WeightSizer, str | None]:
    files = requirements.weight_files
    ggufs = [f for f in files if f.format == "gguf"]
    if ggufs:
        smallest = min(ggufs, key=lambda f: f.size_bytes)
        return FileSize(smallest.size_bytes), smallest.name
    for fmt in ("safetensors", "bin"):
        group: list[WeightFile] = [f for f in files if f.format == fmt]
        if group:
            return FileSize(sum(f.size_bytes for f in group)), None
    return Unquantized(requirements.total_parameters, 16), None
