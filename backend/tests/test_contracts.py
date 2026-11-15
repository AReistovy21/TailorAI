import json
from pathlib import Path

import pytest

from app.main import create_app

# create_app() reads SUITE_DATABASE_URL and seeds the system roles at startup.
pytestmark = pytest.mark.usefixtures("suite_database_url")

HTTP_METHODS = {"get", "put", "post", "delete", "options", "head", "patch", "trace"}
CONTRACTS_DIR = Path(__file__).resolve().parents[2] / "contracts"


def _openapi_to_flask_path(path: str) -> str:
    return path.replace("{", "<").replace("}", ">")


@pytest.mark.parametrize(
    "contract", sorted(CONTRACTS_DIR.glob("*.openapi.json")), ids=lambda p: p.name
)
def test_contract_given_paths_every_method_is_registered(contract: Path) -> None:
    spec = json.loads(contract.read_text(encoding="utf-8"))
    routes = {
        (rule.rule, method)
        for rule in create_app().url_map.iter_rules()
        for method in rule.methods or ()
    }
    expected = {
        (_openapi_to_flask_path(path), method.upper())
        for path, operations in spec["paths"].items()
        for method in operations
        if method
        in HTTP_METHODS  # path-level keys like "parameters" are not operations
    }
    assert expected <= routes
