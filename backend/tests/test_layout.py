from pathlib import Path

import pytest

from app.main import create_app

pytestmark = pytest.mark.usefixtures("core_database_url")

APP_DIR = Path(__file__).resolve().parents[1] / "app"


def test_app_given_core_layout_has_no_suite_or_fit_package() -> None:
    assert not (APP_DIR / "suite").exists()
    assert not (APP_DIR / "fit").exists()


def test_url_map_given_core_layout_serves_only_auth_and_lab_paths() -> None:
    paths = {rule.rule for rule in create_app().url_map.iter_rules()}

    assert not {p for p in paths if p.startswith(("/api/suite", "/api/fit"))}
    assert "/api/auth/login" in paths
    assert "/api/lab/jobs/<jobId>/stream" in paths
