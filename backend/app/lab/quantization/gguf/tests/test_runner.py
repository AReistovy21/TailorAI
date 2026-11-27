"""P2.6: the real subprocess runner and the factory that finds the llama.cpp tools."""

import os
import sys
import time
import uuid
from pathlib import Path
from typing import cast

import pytest

from app.core.jobs.runner import JobContext
from app.db.lab import build_lab_sessionmaker
from app.lab.quantization.gguf.plugin import build_gguf_plugin, run_command
from app.lab.quantization.imatrix import DbImatrixCache
from app.lab.quantization.tests.test_quantization_api import (  # noqa: F401  # fixture
    lab_url,
)
from app.lab.recipes.schema import Recipe

EXE = ".exe" if sys.platform == "win32" else ""


# The grandchild inherits stdout: the reader only ends when it is killed too.
GRANDCHILD = (
    "import subprocess, sys, time; "
    "subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)']); "
    "time.sleep(30)"
)


def _never() -> bool:
    return False


def test_run_command_sends_each_line_to_log_and_returns_the_exit_code() -> None:
    lines: list[str] = []
    code = run_command(
        [sys.executable, "-c", "print('a'); print('b'); raise SystemExit(3)"],
        lines.append,
        _never,
    )
    assert code == 3
    assert lines == ["a", "b"]


def test_run_command_given_a_cancel_kills_the_process_quickly() -> None:
    started = time.monotonic()
    code = run_command(
        [sys.executable, "-c", GRANDCHILD],
        lambda line: None,
        lambda: True,
    )
    assert code != 0
    assert time.monotonic() - started < 10


def _tools(root: Path) -> None:
    root.mkdir(parents=True, exist_ok=True)
    (root / "convert_hf_to_gguf.py").write_text("")
    for name in ("llama-quantize", "llama-imatrix"):
        (root / f"{name}{EXE}").write_text("")


def _build(tools_dir: Path | None, tmp_path: Path) -> object:
    return build_gguf_plugin(
        tools_dir,
        tmp_path / "work",
        resolve_source=lambda model: tmp_path,
        resolve_dataset=lambda name: tmp_path,
    )


def test_build_gguf_plugin_given_no_directory_returns_none(tmp_path: Path) -> None:
    assert _build(None, tmp_path) is None


def test_build_gguf_plugin_given_a_missing_tool_returns_none(tmp_path: Path) -> None:
    root = tmp_path / "llama.cpp"
    _tools(root)
    (root / f"llama-imatrix{EXE}").unlink()
    assert _build(root, tmp_path) is None


def test_build_gguf_plugin_finds_tools_at_top_level_and_under_build_bin(
    tmp_path: Path,
) -> None:
    root = tmp_path / "llama.cpp"
    root.mkdir()
    (root / "convert_hf_to_gguf.py").write_text("")
    _tools(root / "build" / "bin")
    (root / "build" / "bin" / "convert_hf_to_gguf.py").unlink()

    plugin = build_gguf_plugin(
        root,
        tmp_path / "work",
        resolve_source=lambda model: tmp_path,
        resolve_dataset=lambda name: tmp_path,
    )

    assert plugin is not None
    assert plugin.tools.convert_script == root / "convert_hf_to_gguf.py"
    assert plugin.tools.quantize == root / "build" / "bin" / f"llama-quantize{EXE}"


class _Job:
    def __init__(self) -> None:
        self.lines: list[str] = []
        self.job_id = uuid.uuid4()
        self.progress: list[int] = []

    def log(self, line: str) -> None:
        self.lines.append(line)

    def is_cancelled(self) -> bool:
        return False

    def set_progress(self, percent: int, message: str | None = None) -> None:
        self.progress.append(percent)


@pytest.mark.skipif(
    not (os.environ.get("LLAMA_CPP_DIR") and os.environ.get("GGUF_TEST_MODEL_DIR")),
    reason="needs LLAMA_CPP_DIR and a tiny HF model in GGUF_TEST_MODEL_DIR",
)
def test_real_tools_quantize_a_tiny_model(tmp_path: Path) -> None:
    model = Path(os.environ["GGUF_TEST_MODEL_DIR"])
    plugin = build_gguf_plugin(
        Path(os.environ["LLAMA_CPP_DIR"]),
        tmp_path,
        resolve_source=lambda name: model,
        resolve_dataset=lambda name: model,
        python=os.environ.get("LLAMA_CONVERT_PYTHON"),
    )
    assert plugin is not None
    recipe = Recipe(source_model="tiny", method="gguf", format="Q8_0")

    job = _Job()
    out = plugin.execute(recipe, cast(JobContext, job))

    assert plugin.verify(out)
    assert job.progress == sorted(job.progress)
    # P2.6e: the tensor lines and `Writing:` move the convert, the counter quantize
    assert len(set(job.progress)) >= 8
    assert max(job.progress) == 99


class _TimedJob(_Job):
    def __init__(self) -> None:
        super().__init__()
        self.messages: list[str] = []

    def set_progress(self, percent: int, message: str | None = None) -> None:
        super().set_progress(percent, message)
        if message:
            self.messages.append(message)


@pytest.mark.skipif(
    not (os.environ.get("LLAMA_CPP_DIR") and os.environ.get("GGUF_TEST_MODEL_DIR")),
    reason="needs LLAMA_CPP_DIR and a tiny HF model in GGUF_TEST_MODEL_DIR",
)
def test_real_tools_reuse_the_imatrix_for_a_second_format(
    tmp_path: Path,
    lab_url: str,  # noqa: F811
) -> None:
    model = Path(os.environ["GGUF_TEST_MODEL_DIR"])
    dataset = tmp_path / "calibration.txt"
    # llama-imatrix needs at least two contexts of 512 tokens
    dataset.write_text(
        "\n".join(
            f"Sentence {i}: the river carried {i * 7} stones past the old mill."
            for i in range(400)
        )
    )
    cache = DbImatrixCache(build_lab_sessionmaker(lab_url), tmp_path / "data")
    plugin = build_gguf_plugin(
        Path(os.environ["LLAMA_CPP_DIR"]),
        tmp_path / "work",
        resolve_source=lambda name: model,
        resolve_dataset=lambda name: dataset,
        python=os.environ.get("LLAMA_CONVERT_PYTHON"),
        cache=cache,
    )
    assert plugin is not None
    source = f"real/{uuid.uuid4().hex}"  # a fresh key: the first run must compute

    durations, jobs = [], []
    for fmt in ("Q4_K_M", "IQ4_XS"):
        recipe = Recipe(
            source_model=source, method="gguf", format=fmt, calibration_dataset="d"
        )
        job = _TimedJob()
        start = time.monotonic()
        out = plugin.execute(recipe, cast(JobContext, job))
        durations.append(time.monotonic() - start)
        jobs.append(job)
        assert plugin.verify(out)
    print(f"real two-run durations: {durations[0]:.1f} s, {durations[1]:.1f} s")

    first, second = jobs
    assert any(m.startswith("Calibrating") for m in first.messages)
    assert any("cached" in line.lower() for line in second.lines)
    assert not any(m.startswith("Calibrating") for m in second.messages)
