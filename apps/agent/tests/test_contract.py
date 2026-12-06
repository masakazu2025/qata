"""契約（openapi.yaml）の code・状態コードと、コードの表・応答の形が合っているか。"""

import json
import re
from pathlib import Path
from typing import Any

import pytest
import yaml
from jsonschema.validators import Draft202012Validator

from qata_agent.core.feature import Image
from qata_agent.core.problem import (
    Code,
    QataError,
    ScreenshotFailedError,
    ScreenUnavailableError,
    to_problem,
)
from tests.conftest import Client, Recorder

CONTRACTS = Path(__file__).parents[3] / "contracts"
OPENAPI = CONTRACTS / "qata-agent" / "openapi.yaml"
PROBLEM_SCHEMA = CONTRACTS / "schemas" / "problem.schema.json"
JSON = {"Content-Type": "application/json"}


def contract_codes() -> dict[str, int]:
    description = yaml.safe_load(OPENAPI.read_text(encoding="utf-8"))["info"][
        "description"
    ]
    rows = re.findall(r"^\s*\|\s*([a-z_]+)\s*\|\s*(\d{3})\s*\|", description, re.M)
    return {code: int(status) for code, status in rows}


def result_validator() -> Any:
    """契約の CallResult そのもの（OpenAPI 3.1 の schema は JSON Schema 2020-12）。"""
    components = yaml.safe_load(OPENAPI.read_text(encoding="utf-8"))["components"]
    return Draft202012Validator(
        {"$ref": "#/components/schemas/CallResult", "components": components}
    )


def problem_validator() -> Any:
    return Draft202012Validator(json.loads(PROBLEM_SCHEMA.read_text(encoding="utf-8")))


def test_コードの_code_はみな契約にあり状態コードが同じ() -> None:
    expected = contract_codes()
    assert expected  # 契約から読めている
    actual = {code.value: to_problem(_error(code)).status for code in Code}
    # 契約に code が先に足されても落ちないよう、コードの側が部分集合であることを見る
    assert expected.items() >= actual.items()


@pytest.mark.parametrize(
    "result",
    [
        pytest.param(Image("image/png", b"PNG-bytes"), id="画像"),
        pytest.param([Image("image/png", b"PNG-bytes"), {"ok": True}], id="配列"),
        pytest.param({"ok": True}, id="画像でない値"),
    ],
)
def test_成功の応答は契約のCallResultのスキーマに合う(
    client: Client, recorder: Recorder, result: object
) -> None:
    recorder.behavior = lambda: result
    res = client.request("POST", "/call", '{"function": "echo"}', JSON)
    assert res.status_code == 200
    result_validator().validate(res.json())


def test_契約のスキーマはresultのない成功の応答を断る() -> None:
    """スキーマの突き合わせが、何でも通す形になっていないこと。"""
    assert list(result_validator().iter_errors({"ok": True}))


@pytest.mark.parametrize(
    ("body", "headers", "code"),
    [
        ('{"function": "echo"}', {"Origin": "http://x"}, "origin_not_allowed"),
        (
            '{"function": "echo"}',
            {"Content-Type": "text/plain"},
            "unsupported_media_type",
        ),
        ("[]", {}, "invalid_request"),
        ('{"function": "nothing"}', {}, "unknown_function"),
        ('{"function": "echo", "arguments": {"x": 1}}', {}, "invalid_arguments"),
    ],
)
def test_断りの応答は契約のProblemのスキーマに合いcodeが一致する(
    client: Client, body: str, headers: dict[str, str], code: str
) -> None:
    res = client.request("POST", "/call", body, {**JSON, **headers})
    problem: Any = res.json()
    problem_validator().validate(problem)
    assert problem["code"] == code
    assert problem["status"] == res.status_code


@pytest.mark.parametrize(
    "error",
    [
        ScreenUnavailableError("ロック中"),
        ScreenshotFailedError("撮れない"),
        OSError("x"),
    ],
)
def test_機能のエラーと予期しない例外の応答も契約のProblemのスキーマに合う(
    client: Client, recorder: Recorder, error: Exception
) -> None:
    def fail() -> object:
        raise error

    recorder.behavior = fail
    res = client.request("POST", "/call", '{"function": "echo"}', JSON)
    problem_validator().validate(res.json())


def test_契約のProblemのスキーマはcodeのない応答を断る() -> None:
    bad = {"type": "about:blank", "title": "t", "status": 400}
    assert list(problem_validator().iter_errors(bad))


def _error(code: Code) -> QataError:
    error = QataError("x")
    error.code = code
    return error
