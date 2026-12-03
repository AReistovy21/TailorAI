"""What a run through a paid API costs in calls and tokens, told before it starts."""

import math
from collections.abc import Sequence
from dataclasses import dataclass

from app.core.errors import DomainError
from app.lab.evaluation.judge.pairs import MAX_TOKENS, JudgeTask
from app.lab.evaluation.judge.rubric import SYSTEM_PROMPT, build_prompt

NOTICES = ("task_text_leaves_machine", "paid_calls")


@dataclass(frozen=True)
class ApiCost:
    calls: int
    estimated_input_tokens: int
    max_output_tokens: int
    notices: tuple[str, ...]


def estimate_api_cost(tasks: Sequence[JudgeTask]) -> ApiCost:
    """Two calls per task (both orders); about 4 characters a token; no price (D9)."""
    if not tasks:
        raise DomainError("no_tasks", "there is nothing to judge")
    tokens = sum(
        math.ceil((len(SYSTEM_PROMPT) + len(build_prompt(t, first, second))) / 4)
        for t in tasks
        for first, second in (
            (t.original_answer, t.quantized_answer),
            (t.quantized_answer, t.original_answer),
        )
    )
    calls = 2 * len(tasks)
    return ApiCost(calls, tokens, calls * MAX_TOKENS, NOTICES)
