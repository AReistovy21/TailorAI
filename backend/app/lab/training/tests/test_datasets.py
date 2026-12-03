"""P6.2: JSONL training datasets (API tests need the core and lab test databases)."""

import hashlib
import io
import json
from pathlib import Path

import pytest
from flask.testing import FlaskClient
from sqlalchemy import text

from app.db.lab import build_lab_sessionmaker
from app.lab.quantization.tests.test_quantization_api import (  # noqa: F401  # fixtures
    app,
    data_dir,
    lab_url,
)
from app.lab.training.datasets import MAX_BYTES, parse_jsonl
from conftest import Login, LoginFactory, run

URL = "/api/lab/training-datasets"
INSTR = {"prompt": "hi", "completion": "hello"}
CHAT = {"messages": [{"role": "user", "content": "hi"}]}


def _jsonl(*rows: object) -> bytes:
    return "".join(json.dumps(r) + "\n" for r in rows).encode()


def test_parse_jsonl_given_instruction_rows_returns_format_and_count() -> None:
    assert parse_jsonl(io.BytesIO(_jsonl(INSTR, INSTR))) == ("instruction", 2)


def test_parse_jsonl_given_chat_rows_returns_chat() -> None:
    assert parse_jsonl(io.BytesIO(_jsonl(CHAT))) == ("chat", 1)


@pytest.mark.parametrize(
    ("content", "line"),
    [
        (_jsonl(INSTR, INSTR) + b"{not json\n", 3),
        (_jsonl(INSTR, CHAT), 2),  # mixed formats
        (_jsonl(CHAT, INSTR), 2),
        (_jsonl(INSTR, {"prompt": "x"}), 2),
        (_jsonl(INSTR, {"prompt": 1, "completion": "x"}), 2),
        (_jsonl({"messages": []}), 1),
        (_jsonl({"messages": [{"role": "robot", "content": "x"}]}), 1),
        (_jsonl({"messages": [{"role": "user"}]}), 1),
        (_jsonl(INSTR) + b"\n" + _jsonl(INSTR), 2),  # blank line
        (_jsonl(INSTR) + b"[1]\n", 2),
        (_jsonl(INSTR) + b"\xff\xfe\n", 2),  # not UTF-8
    ],
)
def test_parse_jsonl_given_a_bad_line_names_its_number(
    content: bytes, line: int
) -> None:
    from app.lab.training.datasets import DatasetInvalidError

    with pytest.raises(DatasetInvalidError) as error:
        parse_jsonl(io.BytesIO(content))
    assert f"line {line}" in error.value.message


def test_parse_jsonl_given_an_empty_file_is_invalid() -> None:
    from app.lab.training.datasets import DatasetInvalidError

    with pytest.raises(DatasetInvalidError):
        parse_jsonl(io.BytesIO(b""))


@pytest.fixture(autouse=True)
def clean(lab_url: str) -> None:  # noqa: F811  # fixture of the imported module
    async def go() -> None:
        async with build_lab_sessionmaker(lab_url)() as s:
            await s.execute(text("TRUNCATE training_datasets"))
            await s.commit()

    run(go())


def _post(
    client: FlaskClient,
    session: Login,
    content: bytes,
    filename: str = "../../evil.jsonl",
    **form: str,
) -> object:
    return client.post(
        URL,
        data={"file": (io.BytesIO(content), filename), **form},
        headers=session.headers,
        content_type="multipart/form-data",
    )


def test_import_stores_the_file_hashed_under_its_own_folder(
    client: FlaskClient,
    login: LoginFactory,
    data_dir: Path,  # noqa: F811
) -> None:
    session = login()
    content = _jsonl(INSTR, INSTR, INSTR)
    response = _post(client, session, content)
    assert response.status_code == 201  # type: ignore[attr-defined]
    body = response.get_json()  # type: ignore[attr-defined]
    assert body["format"] == "instruction" and body["rows"] == 3
    assert body["sizeBytes"] == len(content)
    assert body["sha256"] == hashlib.sha256(content).hexdigest()
    assert body["name"] == "evil.jsonl"  # the client path is reduced to a name
    assert "path" not in body and "ownerId" not in body
    files = list((data_dir / "training-datasets").iterdir())
    assert len(files) == 1 and files[0].read_bytes() == content
    assert "evil" not in files[0].name


def test_import_given_a_name_uses_it(client: FlaskClient, login: LoginFactory) -> None:
    session = login()
    body = _post(client, session, _jsonl(CHAT), name="my set").get_json()  # type: ignore[attr-defined]
    assert body["name"] == "my set" and body["format"] == "chat"


def test_import_given_an_invalid_line_returns_422_and_keeps_nothing(
    client: FlaskClient,
    login: LoginFactory,
    data_dir: Path,  # noqa: F811
) -> None:
    session = login()
    response = _post(client, session, _jsonl(INSTR, CHAT))
    assert response.status_code == 422  # type: ignore[attr-defined]
    detail = response.get_json()["detail"]  # type: ignore[attr-defined]
    assert detail["code"] == "dataset_invalid" and "line 2" in detail["message"]
    folder = data_dir / "training-datasets"
    assert not folder.exists() or list(folder.iterdir()) == []
    assert client.get(URL).get_json()["total"] == 0


def test_import_given_a_file_over_the_limit_returns_413(
    client: FlaskClient,
    login: LoginFactory,
    data_dir: Path,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.lab.training.datasets.MAX_BYTES", 100)
    session = login()
    response = _post(client, session, _jsonl(*[INSTR] * 20))
    assert response.status_code == 413  # type: ignore[attr-defined]
    assert response.get_json()["detail"]["code"] == "dataset_too_large"  # type: ignore[attr-defined]
    folder = data_dir / "training-datasets"
    assert not folder.exists() or list(folder.iterdir()) == []


def test_max_bytes_is_50_mb() -> None:
    assert MAX_BYTES == 50 * 1024 * 1024


def test_import_without_a_file_returns_422(
    client: FlaskClient, login: LoginFactory
) -> None:
    session = login()
    response = client.post(
        URL, data={}, headers=session.headers, content_type="multipart/form-data"
    )
    assert response.status_code == 422


def test_import_given_a_long_name_returns_422(
    client: FlaskClient, login: LoginFactory
) -> None:
    session = login()
    assert _post(client, session, _jsonl(INSTR), name="x" * 101).status_code == 422  # type: ignore[attr-defined]


def test_list_returns_only_the_callers_datasets_with_paging(
    client: FlaskClient, login: LoginFactory
) -> None:
    mine = login()
    _post(client, mine, _jsonl(INSTR))
    _post(client, mine, _jsonl(CHAT))
    other = login()
    _post(client, other, _jsonl(INSTR), name="theirs")
    body = client.get(f"{URL}?limit=1").get_json()
    assert body["total"] == 1 and body["items"][0]["name"] == "theirs"


def test_import_and_list_without_a_session_return_401(client: FlaskClient) -> None:
    assert client.get(URL).status_code == 401
    assert client.post(URL, data={}).status_code == 401
