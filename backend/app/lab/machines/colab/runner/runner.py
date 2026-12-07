"""Colab quantization job runner (P11.8k part 3, refactored onto base in P11.10a).

Thin quantization-specific wrapper around `ColabDetachedRunner`: builds the
quantization launcher script, expected remote GGUF path, local filename, and
result validator, then delegates execution to `ColabDetachedRunner`.

Trust boundary: local SHA-256 verification only proves the file transfer from
Colab arrived intact (because the expected hash originates from the same
untrusted Colab runtime), not that the GGUF matches the original Hugging Face
weights.
"""

from collections.abc import Callable
from pathlib import Path

from app.lab.machines.colab.protocol import ColabApi
from app.lab.machines.colab.runner.base import (
    DEFAULT_MAX_FAILED_POLLS,
    DEFAULT_MAX_TOTAL_LOG_CHARS,
    DEFAULT_POLL_INTERVAL_S,
    DEFAULT_TIMEOUT_S,
    MAX_LOG_LINE_CHARS,
    ColabCancelledError,
    ColabDetachedRunner,
    ColabExecutionError,
    ColabIntegrityError,
    ColabJobConfig,
    ColabTimeoutError,
    validate_standard_result_json,
)
from app.lab.machines.colab.runner.script import (
    REMOTE_WORK_DIR,
    build_launcher_script,
)
from app.lab.machines.colab.runner.spec import (
    QuantizeSpec,
    RunResult,
    output_filename_for_spec,
)

_QUANTIZE_SCRIPT_LEAK_MARKERS: tuple[str, ...] = (
    "LLAMA_CPP_REPO =",
    "LLAMA_CPP_TAG =",
    "snapshot_download(",
    "def _find_quantize_binary(",
)

__all__ = [
    "DEFAULT_MAX_FAILED_POLLS",
    "DEFAULT_MAX_TOTAL_LOG_CHARS",
    "DEFAULT_POLL_INTERVAL_S",
    "DEFAULT_TIMEOUT_S",
    "MAX_LOG_LINE_CHARS",
    "ColabCancelledError",
    "ColabExecutionError",
    "ColabIntegrityError",
    "ColabQuantizeRunner",
    "ColabTimeoutError",
]


class ColabQuantizeRunner:
    """Execute one public-model quantization job on Google Colab and verify transfer.

    The pipeline runs in a detached OS process on the runtime and is monitored
    via short offset-based poll calls. SHA-256 verification only proves the
    downloaded GGUF arrived intact (the expected hash comes from the same
    untrusted Colab runtime), not that the GGUF matches the original Hugging
    Face weights.
    """

    def __init__(
        self,
        api: ColabApi,
        log: Callable[[str], None],
        is_cancelled: Callable[[], bool],
        dest_dir: Path,
        *,
        timeout_s: float = DEFAULT_TIMEOUT_S,
        clock: Callable[[], float] | None = None,
        sleep: Callable[[float], None] | None = None,
        poll_interval_s: float = DEFAULT_POLL_INTERVAL_S,
        max_failed_polls: int = DEFAULT_MAX_FAILED_POLLS,
        max_total_log_chars: int = DEFAULT_MAX_TOTAL_LOG_CHARS,
    ) -> None:
        self._runner = ColabDetachedRunner(
            api,
            log,
            is_cancelled,
            dest_dir,
            timeout_s=timeout_s,
            clock=clock,
            sleep=sleep,
            poll_interval_s=poll_interval_s,
            max_failed_polls=max_failed_polls,
            max_total_log_chars=max_total_log_chars,
        )

    def run(self, spec: QuantizeSpec) -> RunResult:
        """Provision a Colab runtime, run detached quantization, download GGUF."""
        expected_filename = output_filename_for_spec(spec)
        expected_remote_path = f"{REMOTE_WORK_DIR}/{expected_filename}"
        job = ColabJobConfig(
            launcher_script=build_launcher_script(spec),
            expected_remote_path=expected_remote_path,
            expected_filename=expected_filename,
            max_bytes=spec.max_bytes,
            accelerator=spec.accelerator,
            high_ram=spec.high_ram,
            validate_result=lambda raw_json: validate_standard_result_json(
                raw_json,
                expected_remote_path=expected_remote_path,
                expected_filename=expected_filename,
                max_bytes=spec.max_bytes,
            ),
            session_prefix="quant",
            script_leak_markers=_QUANTIZE_SCRIPT_LEAK_MARKERS,
        )
        return self._runner.run(job)
