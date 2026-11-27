"""P2.6: GGUF quantizer plugin on top of llama.cpp tools (runner faked)."""

import sys
import uuid
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import cast

import pytest

from app.core.errors import DomainError
from app.core.jobs.runner import JobContext
from app.lab.quantization.contract import QuantizerPlugin
from app.lab.quantization.gguf.plugin import (
    CommandRunner,
    GgufQuantizer,
    LlamaCppTools,
)
from app.lab.recipes.schema import Recipe

TOOLS = LlamaCppTools(
    python=sys.executable,
    convert_script=Path("llama.cpp/convert_hf_to_gguf.py"),
    quantize=Path("llama.cpp/llama-quantize"),
    imatrix=Path("llama.cpp/llama-imatrix"),
)
MAGIC = b"GGUF" + bytes(8)


class FakeJob:
    def __init__(self) -> None:
        self.lines: list[str] = []
        self.job_id = uuid.uuid4()

    def log(self, line: str) -> None:
        self.lines.append(line)

    def is_cancelled(self) -> bool:
        return False

    def set_progress(self, percent: int, message: str | None = None) -> None:
        pass  # JobContext has it; P2.6d tests record it in test_progress.py


class FakeRunner:
    """Records each command and writes the output file the real tool would."""

    def __init__(self, fail_on: str | None = None) -> None:
        self.calls: list[list[str]] = []
        self.fail_on = fail_on

    def __call__(
        self,
        argv: Sequence[str],
        log: Callable[[str], None],
        is_cancelled: Callable[[], bool],
    ) -> int:
        self.calls.append(list(argv))
        log(f"ran {Path(argv[0]).name}")
        name = Path(argv[0]).name
        out = _value_after(argv, "--outfile") or _value_after(argv, "-o")
        if out is None and name == "llama-quantize":
            out = argv[-2]  # llama-quantize [--imatrix f] <in> <out> <type>
        if out:
            Path(out).write_bytes(MAGIC)  # a failing tool may leave a partial file
        if name == self.fail_on or (self.fail_on == "convert" and "convert" in argv[1]):
            return 2
        return 0


def interrupted_runner(
    argv: Sequence[str], log: Callable[[str], None], is_cancelled: Callable[[], bool]
) -> int:
    out = _value_after(argv, "--outfile")
    if out:
        Path(out).write_bytes(MAGIC)
    raise KeyboardInterrupt


def _value_after(argv: Sequence[str], flag: str) -> str | None:
    return argv[argv.index(flag) + 1] if flag in argv else None


@pytest.fixture
def source(tmp_path: Path) -> Path:
    folder = tmp_path / "src"
    folder.mkdir()
    (folder / "model.safetensors").write_bytes(bytes(1600))
    (folder / "calibration.txt").write_text("hello")
    return folder


def plugin(
    tmp_path: Path, source: Path, runner: CommandRunner
) -> tuple[GgufQuantizer, Path]:
    work = tmp_path / "work"
    return (
        GgufQuantizer(
            TOOLS,
            runner,
            work,
            resolve_source=lambda model: source,
            resolve_dataset=lambda name: source / "calibration.txt",
        ),
        work,
    )


def recipe(fmt: str = "Q4_K_M", dataset: str | None = None) -> Recipe:
    return Recipe(
        source_model="org/m", method="gguf", format=fmt, calibration_dataset=dataset
    )


def run(p: GgufQuantizer, r: Recipe) -> Path:
    return p.execute(r, cast(JobContext, FakeJob()))


def test_plugin_satisfies_the_quantizer_contract(tmp_path: Path, source: Path) -> None:
    p, _ = plugin(tmp_path, source, FakeRunner())
    assert isinstance(p, QuantizerPlugin)
    assert p.metadata.method == "gguf"
    assert p.metadata.formats == {"Q4_K_M", "Q5_K_S", "Q8_0", "IQ4_XS"}
    assert p.metadata.calibration == "optional"


def test_can_handle_only_gguf_recipes_with_a_known_format(
    tmp_path: Path, source: Path
) -> None:
    p, _ = plugin(tmp_path, source, FakeRunner())
    assert p.can_handle(recipe("IQ4_XS")) is True
    assert p.can_handle(recipe("Q3_K_S")) is False
    other = Recipe(source_model="a/b", method="awq", format="Q4_K_M")
    assert p.can_handle(other) is False


def test_execute_given_no_dataset_converts_then_quantizes(
    tmp_path: Path, source: Path
) -> None:
    runner = FakeRunner()
    p, work = plugin(tmp_path, source, runner)

    out = run(p, recipe("Q4_K_M"))

    convert, quantize = runner.calls
    assert convert[:2] == [TOOLS.python, str(TOOLS.convert_script)]
    assert str(source) in convert and _value_after(convert, "--outtype") == "f16"
    assert Path(quantize[0]) == TOOLS.quantize and quantize[-1] == "Q4_K_M"
    assert "--imatrix" not in quantize
    assert out.parent == work and out.read_bytes() == MAGIC
    assert [f.name for f in work.iterdir()] == [out.name]  # f16 intermediate removed


def test_execute_given_a_dataset_runs_imatrix_and_passes_it_to_quantize(
    tmp_path: Path, source: Path
) -> None:
    runner = FakeRunner()
    p, _ = plugin(tmp_path, source, runner)

    run(p, recipe("IQ4_XS", dataset="wiki"))

    convert, imatrix, quantize = runner.calls
    assert Path(imatrix[0]) == TOOLS.imatrix
    assert _value_after(imatrix, "-f") == str(source / "calibration.txt")
    assert _value_after(imatrix, "-m") == _value_after(convert, "--outfile")
    assert _value_after(quantize, "--imatrix") == _value_after(imatrix, "-o")


def test_execute_runs_every_command_as_an_argument_list_of_strings(
    tmp_path: Path, source: Path
) -> None:
    runner = FakeRunner()
    p, _ = plugin(tmp_path, source, runner)
    run(p, recipe("Q8_0", dataset="wiki"))
    assert all(isinstance(a, str) for call in runner.calls for a in call)


def test_execute_given_a_failing_tool_raises_and_cleans_up(
    tmp_path: Path, source: Path
) -> None:
    runner = FakeRunner(fail_on="llama-quantize")
    p, work = plugin(tmp_path, source, runner)

    with pytest.raises(DomainError) as err:
        run(p, recipe("Q4_K_M", dataset="wiki"))

    assert err.value.code == "quantization_failed"
    assert "llama-quantize" in err.value.message
    assert list(work.iterdir()) == []


def test_execute_given_an_interrupt_cleans_up(tmp_path: Path, source: Path) -> None:
    p, work = plugin(tmp_path, source, interrupted_runner)

    with pytest.raises(KeyboardInterrupt):
        run(p, recipe("Q4_K_M"))

    assert list(work.iterdir()) == []


def test_execute_given_the_same_recipe_twice_keeps_the_first_output(
    tmp_path: Path, source: Path
) -> None:
    first, work = plugin(tmp_path, source, FakeRunner())
    out = run(first, recipe("Q4_K_M"))
    second, _ = plugin(tmp_path, source, FakeRunner(fail_on="llama-quantize"))

    with pytest.raises(DomainError):
        run(second, recipe("Q4_K_M"))

    assert out.read_bytes() == MAGIC
    assert [f.name for f in work.iterdir()] == [out.name]


def test_execute_given_a_recipe_it_cannot_handle_raises(
    tmp_path: Path, source: Path
) -> None:
    runner = FakeRunner()
    p, _ = plugin(tmp_path, source, runner)

    with pytest.raises(DomainError) as err:
        run(p, recipe("Q3_K_S"))

    assert err.value.code == "quantizer_not_found"
    assert runner.calls == []


def test_execute_logs_the_tool_output_to_the_job(tmp_path: Path, source: Path) -> None:
    job = FakeJob()
    p, _ = plugin(tmp_path, source, FakeRunner())
    p.execute(recipe(), cast(JobContext, job))
    assert "ran llama-quantize" in job.lines


def test_verify_accepts_a_gguf_file_and_rejects_the_rest(
    tmp_path: Path, source: Path
) -> None:
    p, _ = plugin(tmp_path, source, FakeRunner())
    good, bad, empty = (tmp_path / n for n in ("g", "b", "e"))
    good.write_bytes(MAGIC)
    bad.write_bytes(b"NOPE" + bytes(8))
    empty.write_bytes(b"")
    assert (p.verify(good), p.verify(bad), p.verify(empty)) == (True, False, False)
    assert p.verify(tmp_path / "missing") is False


def test_estimate_orders_formats_by_size_and_stays_below_the_f16_source(
    tmp_path: Path, source: Path
) -> None:
    p, _ = plugin(tmp_path, source, FakeRunner())
    q4, q5, q8 = (
        p.estimate(recipe(f)).size_bytes for f in ("Q4_K_M", "Q5_K_S", "Q8_0")
    )
    assert 0 < q4 < q5 < q8 < 1600
