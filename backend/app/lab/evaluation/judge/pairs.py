"""Judging each (original, quantized) answer pair in both orders."""

import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Literal

from app.core.errors import DomainError
from app.lab.engines.contract import GenerationRequest, InferenceEngine
from app.lab.evaluation.judge.rubric import SYSTEM_PROMPT, build_prompt, parse_reply

logger = logging.getLogger(__name__)

MAX_TOKENS = 256
TEMPERATURE = 0.0

type Order = Literal["original_first", "quantized_first"]


@dataclass(frozen=True)
class JudgeTask:
    task_id: str
    prompt: str
    reference: str
    original_answer: str
    quantized_answer: str


@dataclass(frozen=True)
class Judgment:
    task_id: str
    order: Order
    reply: str
    # Both None when the reply was invalid.
    original_score: int | None
    quantized_score: int | None


def _ask(engine: InferenceEngine, prompt: str) -> str:
    request = GenerationRequest(
        prompt,
        MAX_TOKENS,
        chat=True,
        temperature=TEMPERATURE,
        system_prompt=SYSTEM_PROMPT,
    )
    try:
        return "".join(event.text for event in engine.stream(request))
    except DomainError:
        raise
    except Exception as exc:
        # The traceback may hold host paths: it goes to the log, never the message.
        logger.exception("judge: the engine failed")
        raise DomainError("engine_failed", "The engine failed.") from exc


def _judge(engine: InferenceEngine, task: JudgeTask, order: Order) -> Judgment:
    original, quantized = task.original_answer, task.quantized_answer
    first, second = (
        (original, quantized) if order == "original_first" else (quantized, original)
    )
    reply = _ask(engine, build_prompt(task, first, second))
    try:
        one, two = parse_reply(reply)
    except DomainError:
        return Judgment(task.task_id, order, reply, None, None)
    if order == "original_first":
        return Judgment(task.task_id, order, reply, one, two)
    return Judgment(task.task_id, order, reply, two, one)


def check_unique_ids(tasks: Sequence[JudgeTask]) -> None:
    if len({t.task_id for t in tasks}) != len(tasks):
        raise DomainError("duplicate_task_id", "Two tasks share the same id.")


def judge_pairs(
    engine: InferenceEngine,
    tasks: Sequence[JudgeTask],
    on_judgment: Callable[[Judgment], None] | None = None,
) -> list[Judgment]:
    """Each task in input order, original first then quantized first; never closes.

    `on_judgment` sees each judgment right after it is made, before the next call.
    """
    if not tasks:
        raise DomainError("no_tasks", "At least one task is needed.")
    check_unique_ids(tasks)
    orders: tuple[Order, Order] = ("original_first", "quantized_first")
    judgments: list[Judgment] = []
    for task in tasks:
        for order in orders:
            judgment = _judge(engine, task, order)
            judgments.append(judgment)
            if on_judgment:
                on_judgment(judgment)
    return judgments
