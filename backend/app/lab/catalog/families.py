"""Registry of the model families the catalog can browse."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Family:
    id: str
    label: str
    pipeline_tag: str | None
    tags: tuple[str, ...] = ()


FAMILIES: dict[str, Family] = {
    f.id: f
    for f in (
        Family("llm", "LLM", "text-generation"),
        Family("bert", "BERT", "fill-mask", ("bert",)),
        Family("embedding", "Embedding", "feature-extraction"),
        # Assumption: Laya is ModernBERT-large; change the filter here if it is not.
        Family("mdl", "MDL", "text-classification", ("modernbert",)),
    )
}
