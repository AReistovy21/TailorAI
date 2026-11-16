"""FitPipelineConfig: central parameters from fit_config.json and the environment."""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.settings import DEFAULT_FIT_CONFIG_PATH
from app.fit.recommend.config import FitPipelineConfig

FILE_VALUES = {
    "FIT_MU_PERC": 0.15,
    "FIT_HEADROOM_MIN_GB": 1.0,
    "FIT_CONCURRENCY_FACTOR": 0.30,
    "FIT_ENGINE_OVERHEAD_MAP": {"vllm": 0.5},
}


def _write(tmp_path: Path, values: dict[str, object]) -> Path:
    path = tmp_path / "fit_config.json"
    path.write_text(json.dumps(values), encoding="utf-8")
    return path


def test_load_given_config_file_reads_every_parameter(tmp_path: Path) -> None:
    config = FitPipelineConfig.load(_write(tmp_path, FILE_VALUES), {})

    assert config.mu_perc == 0.15
    assert config.headroom_min_gb == 1.0
    assert config.concurrency_factor == 0.30
    assert config.engine_overhead_map == {"vllm": 0.5}


def test_load_given_environment_variables_they_override_the_file(
    tmp_path: Path,
) -> None:
    env = {"FIT_MU_PERC": "0.2", "FIT_ENGINE_OVERHEAD_MAP": '{"tgi": 1.25}'}

    config = FitPipelineConfig.load(_write(tmp_path, FILE_VALUES), env)

    assert config.mu_perc == 0.2
    assert config.engine_overhead_map == {"tgi": 1.25}
    assert config.headroom_min_gb == 1.0


def test_load_given_missing_parameter_fails(tmp_path: Path) -> None:
    values = {k: v for k, v in FILE_VALUES.items() if k != "FIT_HEADROOM_MIN_GB"}

    with pytest.raises(ValidationError):
        FitPipelineConfig.load(_write(tmp_path, values), {})


def test_load_given_negative_margin_fails(tmp_path: Path) -> None:
    with pytest.raises(ValidationError):
        FitPipelineConfig.load(_write(tmp_path, {**FILE_VALUES, "FIT_MU_PERC": -1}), {})


def test_repository_config_file_holds_the_agreed_defaults() -> None:
    config = FitPipelineConfig.load(DEFAULT_FIT_CONFIG_PATH, {})

    assert config.mu_perc == 0.15
    assert config.headroom_min_gb == 1.0
    assert config.concurrency_factor == 0.30
    assert config.engine_overhead_map
