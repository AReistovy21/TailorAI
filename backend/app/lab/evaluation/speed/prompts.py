"""Prompts from a text file of the user's domain: one prompt per paragraph."""

import re

from app.core.errors import DomainError

_BLANK_LINES = re.compile(r"\n\s*\n")


def prompts_from_text(text: str, max_prompts: int) -> list[str]:
    if max_prompts < 1:
        raise DomainError("metrics_invalid", "At least one prompt is needed.")
    paragraphs = (part.strip() for part in _BLANK_LINES.split(text))
    prompts = [part for part in paragraphs if part][:max_prompts]
    if not prompts:
        raise DomainError("dataset_empty", "The dataset has no text.")
    return prompts
