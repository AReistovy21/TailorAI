"""P3.5b-3a: cases the lead's tests do not cover."""

import uuid
from pathlib import Path

import pytest

from app.core.errors import DomainError
from app.lab.evaluation.judge.outputs import (
    JudgmentLog,
    judge_log_path,
    judge_warnings,
)
from app.lab.evaluation.judge.pairs import Judgment


def test_names_without_leading_letters_have_no_family() -> None:
    assert judge_warnings("org/3-32B", "org/7B") == ()
    assert judge_warnings("", "") == ()


def test_the_family_stops_at_the_first_hyphen_or_digit() -> None:
    assert judge_warnings("a/Llama-3", "b/Llama2") == ("judge_same_family",)
    assert judge_warnings("Meta-Llama-3", "Llama-3") == ()


def test_each_owner_has_a_folder_of_its_own(tmp_path: Path) -> None:
    one = judge_log_path(tmp_path, uuid.uuid4())
    two = judge_log_path(tmp_path, uuid.uuid4())
    assert one.parent != two.parent


def test_a_failed_open_does_not_touch_an_existing_log_on_exit(tmp_path: Path) -> None:
    path = tmp_path / "j.jsonl"
    path.write_text("keep", "utf-8")
    with pytest.raises(DomainError):
        with JudgmentLog(path):
            pass
    assert path.read_text("utf-8") == "keep"


def test_leaving_the_block_without_close_keeps_the_lines(tmp_path: Path) -> None:
    path = tmp_path / "j.jsonl"
    with JudgmentLog(path) as log:
        log.append(Judgment("a", "original_first", "r", 1, 2))
    assert len(path.read_text("utf-8").splitlines()) == 1
