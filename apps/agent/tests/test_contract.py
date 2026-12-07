"""契約（openapi.yaml）の code・状態コードと、コードの表・応答の形が合っているか。"""

import json
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest
import yaml
from fastapi.testclient import TestClient
from jsonschema.validators import Draft202012Validator

from qata_agent.app import create_app
from qata_agent.core.feature import Feature, Image
from qata_agent.core.files import DirEntry, FileStat
from qata_agent.core.keys import KEY_NAMES
from qata_agent.core.problem import (
    Code,
    KeyInputFailedError,
    QataError,
    ScreenshotFailedError,
    to_problem,
)
from qata_agent.features.get_file_info import GetFileInfoArguments, get_file_info
from qata_agent.features.key import PressKeyArguments, press_key
from qata_agent.features.list_directory import (
    ListDirectoryArguments,
    list_directory,
)
from qata_agent.features.screenshot import TakeScreenshotArguments, take_screenshot
from qata_agent.features.write_file import WriteFileArguments, write_file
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


def schema_validator(name: str) -> Any:
    """契約の components.schemas の一つそのもの（JSON Schema 2020-12）。"""
    components = yaml.safe_load(OPENAPI.read_text(encoding="utf-8"))["components"]
    return Draft202012Validator(
        {"$ref": f"#/components/schemas/{name}", "components": components}
    )


def result_validator() -> Any:
    return schema_validator("CallResult")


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


def _result_of(client: Client, recorder: Recorder, result: object) -> Any:
    recorder.behavior = lambda: result
    res = client.request("POST", "/call", '{"function": "echo"}', JSON)
    assert res.status_code == 200
    return res.json()["result"]


def test_成功の応答の画像はImageのスキーマに合う(
    client: Client, recorder: Recorder
) -> None:
    result = _result_of(client, recorder, Image("image/png", b"PNG-bytes"))
    schema_validator("Image").validate(result)


def test_成功の応答の配列の画像の要素はImageのスキーマに合う(
    client: Client, recorder: Recorder
) -> None:
    result = _result_of(client, recorder, [Image("image/png", b"PNG-bytes"), {"a": 1}])
    schema_validator("Image").validate(result[0])


def test_take_screenshotの結果はTakeScreenshotResultのスキーマに合う() -> None:
    class Screen:
        def capture_png(self) -> bytes:
            return b"\x89PNG-bytes"

    class NoWrite:
        def write(self, path: str, data: bytes) -> None:
            raise AssertionError("save_path がないのに書いた")

    feature = Feature(
        "take_screenshot",
        TakeScreenshotArguments,
        lambda args: take_screenshot(args, Screen(), NoWrite()),
    )
    test_client: Any = TestClient(
        create_app({"take_screenshot": feature}), raise_server_exceptions=False
    )
    res = test_client.post(
        "/call", content='{"function": "take_screenshot"}', headers=JSON
    )
    assert res.status_code == 200
    result = res.json()["result"]
    schema_validator("TakeScreenshotResult").validate(result)
    assert result["mime_type"] == "image/png"


def test_press_keyの結果はPressKeyResultのスキーマに合いnullになる() -> None:
    class Keyboard:
        def press(self, key: str) -> None:
            pass

        def press_all(self, keys: Sequence[str]) -> None:
            pass

    feature = Feature(
        "press_key",
        PressKeyArguments,
        lambda args: press_key(args, Keyboard()),
    )
    test_client: Any = TestClient(
        create_app({"press_key": feature}), raise_server_exceptions=False
    )
    res = test_client.post(
        "/call",
        content='{"function": "press_key", "arguments": {"key": "RETURN"}}',
        headers=JSON,
    )
    assert res.status_code == 200
    body = res.json()
    assert "result" in body
    schema_validator("PressKeyResult").validate(body["result"])
    assert body["result"] is None


def test_引数の形は契約のPressKeysArgumentsと同じ並びを断る() -> None:
    validator = schema_validator("PressKeysArguments")
    validator.validate({"keys": ["CONTROL", "A"]})
    assert list(validator.iter_errors({"keys": ["A"]}))
    assert list(validator.iter_errors({"keys": ["A", "A"]}))
    assert list(validator.iter_errors({"keys": ["A", "ENTER"]}))
    assert list(validator.iter_errors({"keys": ["A", "B"], "x": 1}))


def test_キーの名前の一覧は契約のKeyNameと同じ() -> None:
    components = yaml.safe_load(OPENAPI.read_text(encoding="utf-8"))["components"]
    assert tuple(components["schemas"]["KeyName"]["enum"]) == KEY_NAMES


def test_引数の形は契約のPressKeyArgumentsと同じ名前を断る() -> None:
    validator = schema_validator("PressKeyArguments")
    validator.validate({"key": "A"})
    assert list(validator.iter_errors({"key": "ENTER"}))
    assert list(validator.iter_errors({"key": "A", "x": 1}))


@pytest.mark.parametrize(
    "bad",
    [
        {"type": "image", "mime_type": "image/png"},
        {"type": "image", "mime_type": "image/jpeg", "data": "AA=="},
        {"type": "image", "mime_type": "image/png", "data": "AA==", "extra": 1},
        {"mime_type": "image/png", "data": "AA=="},
    ],
    ids=["dataがない", "mime_typeが列挙の外", "余分な欄", "typeがない"],
)
def test_契約のImageのスキーマは欄の足りない画像と余分な欄のある画像を断る(
    bad: object,
) -> None:
    assert list(schema_validator("Image").iter_errors(bad))
    assert list(schema_validator("TakeScreenshotResult").iter_errors(bad))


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
        ScreenshotFailedError("撮れない"),
        KeyInputFailedError("送れない"),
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


def test_引数の形は契約のReadFileArgumentsと同じ文字コードを断る() -> None:
    validator = schema_validator("ReadFileArguments")
    validator.validate({"path": "C:\\a.log"})
    validator.validate({"path": "C:\\a.log", "encoding": "cp932"})
    assert list(validator.iter_errors({"path": "C:\\a.log", "encoding": "latin-1"}))
    assert list(validator.iter_errors({"encoding": "utf-8"}))
    assert list(validator.iter_errors({"path": "C:\\a.log", "x": 1}))
    assert schema_validator("ReadFileResult").is_valid("text")
    assert not schema_validator("ReadFileResult").is_valid(None)


def test_引数の形は契約のGetFileInfoArgumentsと同じ欄を断る() -> None:
    validator = schema_validator("GetFileInfoArguments")
    validator.validate({"path": "C:\\a.exe"})
    validator.validate({"path": "C:\\a.exe", "hash": True})
    assert list(validator.iter_errors({"hash": True}))
    assert list(validator.iter_errors({"path": "C:\\a.exe", "hash": "yes"}))
    assert list(validator.iter_errors({"path": "C:\\a.exe", "x": 1}))


def test_get_file_infoの結果はGetFileInfoResultのスキーマに合う() -> None:
    class Files:
        def stat(self, path: str, with_hash: bool) -> FileStat:
            if path.endswith("none"):
                raise FileNotFoundError
            return FileStat(3, 134411653231234567, 134411653231234567, "1.2.3.4", None)

    validator = schema_validator("GetFileInfoResult")
    for path in ("C:\\a.exe", "C:\\none"):
        result = get_file_info(GetFileInfoArguments(path=path), Files())
        validator.validate(result)


def _error(code: Code) -> QataError:
    error = QataError("x")
    error.code = code
    return error


def test_引数の形は契約のListDirectoryArgumentsと同じ欄を断る() -> None:
    validator = schema_validator("ListDirectoryArguments")
    validator.validate({"path": "C:\\app"})
    assert list(validator.iter_errors({}))
    assert list(validator.iter_errors({"path": "C:\\app", "x": 1}))


def test_list_directoryの結果はListDirectoryResultのスキーマに合う() -> None:
    class Folders:
        def scan(self, path: str) -> list[DirEntry]:
            t = 134411653231234567
            return [DirEntry("a", "file", 3, t), DirEntry("b", "link", None, t)]

    result = list_directory(ListDirectoryArguments(path="C:\\app"), Folders())
    schema_validator("ListDirectoryResult").validate(result)


def test_引数の形は契約のWriteFileArgumentsと同じ欄を断る() -> None:
    validator = schema_validator("WriteFileArguments")
    validator.validate({"path": "C:\\a.ini", "content": "x", "bom": True})
    assert list(validator.iter_errors({"path": "C:\\a.ini"}))
    assert list(validator.iter_errors({"path": "C:\\a.ini", "content": "x", "y": 1}))
    assert list(
        validator.iter_errors({"path": "C:\\a.ini", "content": "x", "encoding": "x"})
    )


def test_write_fileの結果はWriteFileResultのスキーマに合う() -> None:
    class Writer:
        def write(self, path: str, data: bytes) -> None:
            pass

    result = write_file(WriteFileArguments(path="C:\\a.ini", content="x"), Writer())
    schema_validator("WriteFileResult").validate(result)
