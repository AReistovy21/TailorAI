from pathlib import Path

import pytest

from app.core.settings import Settings

DB = "postgresql+asyncpg://u:p@localhost/db"
REDIS = "redis://localhost:6379/0"


def _env(monkeypatch: pytest.MonkeyPatch, origin: str | None) -> None:
    monkeypatch.setenv("SUITE_DATABASE_URL", DB)
    monkeypatch.setenv("REDIS_URL", REDIS)
    if origin is None:
        monkeypatch.delenv("ALLOWED_ORIGIN", raising=False)
    else:
        monkeypatch.setenv("ALLOWED_ORIGIN", origin)


@pytest.mark.parametrize(
    "origin", ["http://localhost:5173", "https://suite.tailor.example"]
)
def test_settings_from_env_given_explicit_origin_keeps_it(
    monkeypatch: pytest.MonkeyPatch, origin: str
) -> None:
    _env(monkeypatch, origin)
    assert Settings.from_env().allowed_origin == origin


def test_settings_from_env_given_no_origin_fails_at_startup(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _env(monkeypatch, None)
    with pytest.raises(RuntimeError, match="ALLOWED_ORIGIN"):
        Settings.from_env()


@pytest.mark.parametrize(
    "origin",
    [
        "*",
        "https://*.tailor.example",
        "http://a.example,http://b.example",
        "http://localhost:5173/",
        "http://localhost:5173/app",
        "localhost:5173",
        "ftp://files.example",
    ],
)
def test_settings_given_wildcard_list_or_non_origin_value_fails(origin: str) -> None:
    with pytest.raises(ValueError, match="ALLOWED_ORIGIN"):
        Settings(suite_database_url=DB, redis_url=REDIS, allowed_origin=origin)


def test_settings_from_env_given_fit_paths_reads_them(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _env(monkeypatch, "http://localhost:5173")
    monkeypatch.setenv("FIT_CONFIG_PATH", "conf/fit.json")
    monkeypatch.setenv("FIT_SNAPSHOT_PATH", "snapshots/s1.duckdb")

    settings = Settings.from_env()

    assert settings.fit_config_path == Path("conf/fit.json")
    assert settings.fit_snapshot_path == Path("snapshots/s1.duckdb")


def test_settings_from_env_given_no_model_path_uses_default_gemma_2b(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _env(monkeypatch, "http://localhost:5173")
    monkeypatch.delenv("FIT_LOCAL_MODEL_PATH", raising=False)
    assert (
        Settings.from_env().fit_local_model_path == "models/gemma-2-2b-it-q4_k_m.gguf"
    )


def test_settings_from_env_given_model_path_uses_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _env(monkeypatch, "http://localhost:5173")
    monkeypatch.setenv("FIT_LOCAL_MODEL_PATH", "models/gemma-2-9b-it-q4_k_m.gguf")
    assert (
        Settings.from_env().fit_local_model_path == "models/gemma-2-9b-it-q4_k_m.gguf"
    )
