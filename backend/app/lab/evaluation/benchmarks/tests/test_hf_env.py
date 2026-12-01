"""P3.5a: Hugging Face caches pointed at `<data dir>/benchmarks`, offline on demand.

`datasets` and `huggingface_hub` read these settings at import time, so the
context must set the module values too, not only the environment variables.
"""

import os
from pathlib import Path

import datasets  # type: ignore[import-untyped]  # datasets ships no py.typed
import huggingface_hub.constants as hub
import pytest

from app.lab.evaluation.benchmarks.hf_env import hf_datasets


def _inside(value: object, root: Path) -> bool:
    return Path(str(value)).resolve().is_relative_to(root.resolve())


def test_hf_datasets_given_offline_points_every_cache_inside_the_folder(
    tmp_path: Path,
) -> None:
    with hf_datasets(tmp_path, offline=True) as cache:
        assert cache == tmp_path / "benchmarks"
        assert os.environ["HF_HUB_OFFLINE"] == "1"
        assert os.environ["HF_DATASETS_OFFLINE"] == "1"
        assert datasets.config.HF_HUB_OFFLINE is True
        assert hub.HF_HUB_OFFLINE is True
        for value in (
            os.environ["HF_HOME"],
            os.environ["HF_DATASETS_CACHE"],
            datasets.config.HF_DATASETS_CACHE,
            datasets.config.DOWNLOADED_DATASETS_PATH,
            datasets.config.EXTRACTED_DATASETS_PATH,
            datasets.config.HF_MODULES_CACHE,
            hub.HF_HUB_CACHE,
            hub.HF_XET_CACHE,
            hub.HF_ASSETS_CACHE,
            hub.HF_HOME,
            hub.AGENT_HARNESSES_PATH,
        ):
            assert _inside(value, cache)


def test_hf_datasets_given_online_turns_offline_mode_off(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(hub, "HF_HUB_OFFLINE", True)
    with hf_datasets(tmp_path, offline=False):
        assert os.environ["HF_HUB_OFFLINE"] == "0"
        assert datasets.config.HF_HUB_OFFLINE is False
        assert hub.HF_HUB_OFFLINE is False
    assert hub.HF_HUB_OFFLINE is True


def test_hf_datasets_after_the_block_restores_everything(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("HF_HUB_OFFLINE", raising=False)
    monkeypatch.setenv("HF_HOME", "previous-home")
    before = (datasets.config.HF_DATASETS_CACHE, hub.HF_HUB_CACHE, hub.HF_HUB_OFFLINE)
    with pytest.raises(RuntimeError), hf_datasets(tmp_path, offline=True):
        raise RuntimeError("boom")
    assert "HF_HUB_OFFLINE" not in os.environ
    assert os.environ["HF_HOME"] == "previous-home"
    after = (datasets.config.HF_DATASETS_CACHE, hub.HF_HUB_CACHE, hub.HF_HUB_OFFLINE)
    assert after == before
