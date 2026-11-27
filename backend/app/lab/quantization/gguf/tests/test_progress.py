"""P2.6d: the GGUF plugin reports progress through JobContext.set_progress."""

import uuid
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import cast

from app.core.jobs.runner import JobContext
from app.lab.quantization.gguf.tests.test_plugin import (  # noqa: F401  # fixtures
    MAGIC,
    TOOLS,
    GgufQuantizer,
    _value_after,
    plugin,
    recipe,
    source,
)


class ProgressJob:
    def __init__(self) -> None:
        self.job_id = uuid.uuid4()
        self.progress: list[tuple[int, str | None]] = []

    def log(self, line: str) -> None:
        pass

    def is_cancelled(self) -> bool:
        return False

    def set_progress(self, percent: int, message: str | None = None) -> None:
        self.progress.append((percent, message))


class ScriptedRunner:
    """Prints the lines given per tool and writes the file the tool would."""

    def __init__(self, lines: dict[str, list[str]] | None = None) -> None:
        self.lines = lines or {}

    def __call__(
        self,
        argv: Sequence[str],
        log: Callable[[str], None],
        is_cancelled: Callable[[], bool],
    ) -> int:
        name = "convert" if "convert" in str(argv[1]) else Path(argv[0]).name
        for line in self.lines.get(name, []):
            log(line)
        out = _value_after(argv, "--outfile") or _value_after(argv, "-o")
        if out is None and name == "llama-quantize":
            out = argv[-2]
        if out:
            Path(out).write_bytes(MAGIC)
        return 0


def execute(
    tmp_path: Path, source: Path, runner: ScriptedRunner, dataset: str | None = None
) -> list[tuple[int, str | None]]:
    p, _ = plugin(tmp_path, source, runner)
    job = ProgressJob()
    p.execute(recipe(dataset=dataset), cast(JobContext, job))
    return job.progress


def percents(steps: list[tuple[int, str | None]], stage: str) -> list[int]:
    return [p for p, m in steps if m and m.startswith(stage)]


def test_execute_reports_the_stages_in_order_and_never_goes_backwards(
    tmp_path: Path, source: Path
) -> None:
    steps = execute(tmp_path, source, ScriptedRunner())
    values = [p for p, _ in steps]
    assert values == sorted(values)
    assert all(0 <= v <= 99 for v in values)  # 100 is set by the job runner on success
    stages = [m.split()[0] for _, m in steps if m]
    assert stages.index("Converting") < stages.index("Quantizing")


def test_execute_given_a_dataset_reports_a_calibration_stage_between_the_two(
    tmp_path: Path, source: Path
) -> None:
    steps = execute(tmp_path, source, ScriptedRunner(), dataset="calibration")
    stages = [m.split()[0] for _, m in steps if m]
    order = [stages.index(s) for s in ("Converting", "Calibrating", "Quantizing")]
    assert order == sorted(order)


def test_execute_given_no_dataset_has_no_calibration_stage(
    tmp_path: Path, source: Path
) -> None:
    steps = execute(tmp_path, source, ScriptedRunner())
    assert not percents(steps, "Calibrating")


def test_execute_moves_the_bar_inside_quantize_from_its_counter_lines(
    tmp_path: Path, source: Path
) -> None:
    runner = ScriptedRunner(
        {"llama-quantize": ["[   1/ 100]", "[  50/ 100]", "[ 100/ 100]"]}
    )
    quantizing = percents(execute(tmp_path, source, runner), "Quantizing")
    assert quantizing == sorted(quantizing)
    assert len(set(quantizing)) >= 3  # start, a middle value and the end
    assert max(quantizing) <= 99


def test_execute_moves_the_bar_inside_convert_from_its_writing_percent(
    tmp_path: Path, source: Path
) -> None:
    runner = ScriptedRunner({"convert": ["Writing:  25%|##", "Writing:  75%|######"]})
    converting = percents(execute(tmp_path, source, runner), "Converting")
    assert converting == sorted(converting)
    assert len(set(converting)) >= 3


def test_execute_given_output_it_cannot_parse_still_reports_each_stage(
    tmp_path: Path, source: Path
) -> None:
    runner = ScriptedRunner({"llama-quantize": ["something unexpected", "[x/y]"]})
    steps = execute(tmp_path, source, runner)
    assert percents(steps, "Converting") and percents(steps, "Quantizing")


def test_execute_given_a_counter_above_its_total_stays_within_the_stage(
    tmp_path: Path, source: Path
) -> None:
    runner = ScriptedRunner({"llama-quantize": ["[ 150/ 100]", "[   0/   0]"]})
    assert max(p for p, _ in execute(tmp_path, source, runner)) <= 99
