"""Point the Hugging Face caches at `<data dir>/benchmarks` and set offline mode."""

import os
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import datasets  # type: ignore[import-untyped]  # datasets ships no py.typed
import huggingface_hub.constants as hub

# The settings are process-wide, so a preparation and an evaluation take turns.
_LOCK = threading.Lock()


def _settings(cache: Path, offline: bool) -> list[tuple[object, str, object]]:
    data = cache / "datasets"
    downloads = data / "downloads"
    # datasets and huggingface_hub read the environment once at import time, so their
    # module values are set too; the variables cover anything imported later. The
    # token paths stay, so a token the user saved still opens gated datasets.
    return [
        (hub, "HF_HUB_OFFLINE", offline),
        (hub, "HF_HOME", str(cache)),
        (hub, "AGENT_HARNESSES_PATH", str(cache / ".agent_harnesses.json")),
        (hub, "HF_HUB_CACHE", str(cache / "hub")),
        (hub, "HF_XET_CACHE", str(cache / "xet")),
        (hub, "HF_ASSETS_CACHE", str(cache / "assets")),
        (datasets.config, "HF_HUB_OFFLINE", offline),
        (datasets.config, "HF_DATASETS_OFFLINE", offline),
        (datasets.config, "HF_DATASETS_CACHE", data),
        (datasets.config, "HF_MODULES_CACHE", cache / "modules"),
        (datasets.config, "DOWNLOADED_DATASETS_PATH", downloads),
        (datasets.config, "EXTRACTED_DATASETS_PATH", downloads / "extracted"),
    ]


@contextmanager
def hf_datasets(data_dir: Path, *, offline: bool) -> Iterator[Path]:
    """Inside the block every HF cache is under `<data_dir>/benchmarks` (yielded)."""
    cache = data_dir / "benchmarks"
    flag = "1" if offline else "0"
    env = {
        "HF_HOME": str(cache),
        "HF_DATASETS_CACHE": str(cache / "datasets"),
        "HF_HUB_OFFLINE": flag,
        "HF_DATASETS_OFFLINE": flag,
    }
    settings = _settings(cache, offline)
    with _LOCK:
        old_env = {key: os.environ.get(key) for key in env}
        old_values = [
            (owner, name, getattr(owner, name)) for owner, name, _ in settings
        ]
        try:
            os.environ.update(env)
            for owner, name, value in settings:
                setattr(owner, name, value)
            yield cache
        finally:
            for owner, name, value in old_values:
                setattr(owner, name, value)
            for key, previous in old_env.items():
                if previous is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = previous
