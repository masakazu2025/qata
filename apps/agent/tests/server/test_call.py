import base64

import pytest

from tests.conftest import Client, Recorder, Reply

JSON = {"Content-Type": "application/json"}
VALID = '{"function": "echo", "arguments": {}}'


def post(client: Client, body: str | bytes, **headers: str) -> Reply:
    return client.request("POST", "/call", body, {**JSON, **headers})


def test_CALL_RULE_07_呼び出しを実行して結果を200で返す(
    client: Client, recorder: Recorder
) -> None:
    """CALL-RULE-07、CALL-SEQ-01"""
    res = post(client, '{"function": "echo", "arguments": {"value": 2}}')
    assert res.status_code == 200
    assert recorder.calls[0].value == 2
    assert res.json() == {
        "result": {
            "type": "image",
            "mime_type": "image/png",
            "data": base64.b64encode(b"\x89PNG").decode(),
        }
    }


def test_引数を省いたら空の引数と同じに実行する(
    client: Client, recorder: Recorder
) -> None:
    assert post(client, '{"function": "echo"}').status_code == 200
    assert len(recorder.calls) == 1


def test_画像でない結果はそのまま入れ画像の配列は要素だけ変える(
    client: Client, recorder: Recorder
) -> None:
    recorder.behavior = lambda: {"ok": True}
    assert post(client, VALID).json() == {"result": {"ok": True}}


@pytest.mark.parametrize(
    ("body", "headers", "expected"),
    [
        pytest.param(
            VALID,
            {"Origin": "http://example.com"},
            (403, "origin_not_allowed"),
            id="CALL-RULE-01",
        ),
        pytest.param(
            VALID,
            {"Content-Type": "text/plain"},
            (415, "unsupported_media_type"),
            id="CALL-RULE-02",
        ),
        pytest.param(
            "x" * (1024 * 1024 + 1), {}, (400, "invalid_request"), id="CALL-RULE-03"
        ),
        pytest.param("{", {}, (400, "invalid_request"), id="CALL-RULE-04-json でない"),
        pytest.param(
            "[]", {}, (400, "invalid_request"), id="CALL-RULE-04-object でない"
        ),
        pytest.param(
            '{"arguments": {}}',
            {},
            (400, "invalid_request"),
            id="CALL-RULE-04-function がない",
        ),
        pytest.param(
            '{"function": 1}',
            {},
            (400, "invalid_request"),
            id="CALL-RULE-04-function が数",
        ),
        pytest.param(
            '{"function": "echo", "arguments": []}',
            {},
            (400, "invalid_request"),
            id="CALL-RULE-04-arguments が配列",
        ),
        pytest.param(
            '{"function": "echo", "extra": 1}',
            {},
            (400, "invalid_request"),
            id="CALL-RULE-04-ほかの欄",
        ),
        pytest.param(
            '{"function": "no_such_function"}',
            {},
            (404, "unknown_function"),
            id="CALL-RULE-05",
        ),
        pytest.param(
            '{"function": "echo", "arguments": {"x": 1}}',
            {},
            (400, "invalid_arguments"),
            id="CALL-RULE-06",
        ),
    ],
)
def test_断る呼び出しは機能を呼ばず状態コードとcodeのproblemを返す(
    client: Client,
    recorder: Recorder,
    body: str,
    headers: dict[str, str],
    expected: tuple[int, str],
) -> None:
    """CALL-SEQ-02"""
    status, code = expected
    res = post(client, body, **headers)
    assert res.status_code == status
    assert res.content_type == "application/problem+json"
    assert res.json()["code"] == code
    assert res.json()["status"] == status
    assert recorder.calls == []


def test_Content_Typeがないときも断り大文字小文字とパラメーターは見ない(
    client: Client, recorder: Recorder
) -> None:
    """CALL-RULE-02"""
    res = client.request("POST", "/call", VALID)
    assert res.json()["code"] == "unsupported_media_type"
    assert (
        post(
            client, VALID, **{"Content-Type": "Application/JSON; charset=utf-8"}
        ).status_code
        == 200
    )


def test_CALL_RULE_01_Originとtext_plainが重なったらOriginの断りを返す(
    client: Client,
) -> None:
    """CALL-RULE-01"""
    res = post(client, "{", Origin="http://127.0.0.1", **{"Content-Type": "text/plain"})
    assert res.json()["code"] == "origin_not_allowed"


def test_CALL_RULE_02_text_plainと壊れた本文が重なったらmedia_typeの断りを返す(
    client: Client,
) -> None:
    """CALL-RULE-02"""
    res = post(client, "{", **{"Content-Type": "text/plain"})
    assert res.json()["code"] == "unsupported_media_type"


def test_CALL_RULE_04_本文が不正で名前も知らないときは本文の断りを返す(
    client: Client,
) -> None:
    """CALL-RULE-04"""
    res = post(client, '{"function": "no_such_function", "extra": 1}')
    assert res.json()["code"] == "invalid_request"


def test_CALL_RULE_05_名前が知らず引数も誤りなら名前の断りを返す(
    client: Client,
) -> None:
    """CALL-RULE-05"""
    res = post(client, '{"function": "no_such", "arguments": []}')
    assert res.json()["code"] == "invalid_request"
    res = post(client, '{"function": "no_such", "arguments": {"x": 1}}')
    assert res.json()["code"] == "unknown_function"


def test_CALL_SEQ_03_機能がcodeを持つ例外で終わったらそのcodeで返す(
    client: Client, recorder: Recorder
) -> None:
    """CALL-SEQ-03"""
    from qata_agent.core.problem import ScreenUnavailableError

    def fail() -> object:
        raise ScreenUnavailableError("画面がロックされている")

    recorder.behavior = fail
    res = post(client, VALID)
    assert (res.status_code, res.json()["code"]) == (409, "screen_unavailable")


def test_CALL_SEQ_04_予期しない例外はinternal_errorにして中の様子を出さない(
    client: Client, recorder: Recorder
) -> None:
    """CALL-SEQ-04"""

    def fail() -> object:
        raise RuntimeError("C:/secret/path.py の中の様子")

    recorder.behavior = fail
    res = post(client, VALID)
    assert (res.status_code, res.json()["code"]) == (500, "internal_error")
    assert "secret" not in res.text
    assert "Traceback" not in res.text


@pytest.mark.parametrize(
    ("method", "path"),
    [("GET", "/call"), ("POST", "/take_screenshot"), ("GET", "/screenshot")],
)
def test_POST_callのほかのパスとメソッドは何も実行せず404か405を返す(
    client: Client, recorder: Recorder, method: str, path: str
) -> None:
    res = client.request(method, path, VALID, JSON)
    assert res.status_code in (404, 405)
    assert recorder.calls == []
