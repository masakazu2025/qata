import json

import pytest

from qata_server.agent.model import read_result
from qata_server.errors import AgentBadResponseError, AgentProblemError
from tests.conftest import PNG


def body(value: object) -> bytes:
    return json.dumps(value).encode()


def test_RESP_RULE_01_契約の成功の形なら_result_の値を返す() -> None:
    """RESP-RULE-01"""
    assert read_result(200, body({"result": PNG})) == PNG
    assert read_result(200, body({"result": [PNG, {"ok": True}]})) == [
        PNG,
        {"ok": True},
    ]


@pytest.mark.parametrize(
    "raw",
    [
        pytest.param(b"not json", id="JSON でない"),
        pytest.param(body([1]), id="object でない"),
        pytest.param(body({}), id="result がない"),
        pytest.param(body({"result": 1, "x": 2}), id="ほかの欄がある"),
        pytest.param(
            body({"result": {**PNG, "mime_type": "image/jpeg"}}), id="画像の mime_type"
        ),
        pytest.param(
            body({"result": {"type": "image", "mime_type": "image/png"}}),
            id="画像の data がない",
        ),
        pytest.param(
            body({"result": [PNG, {**PNG, "data": 1}]}), id="配列の要素の画像の形"
        ),
        pytest.param(b"\xff\xfe", id="UTF-8 でない"),
    ],
)
def test_RESP_RULE_02_200_でも成功の形に合わなければ_agent_bad_response(
    raw: bytes,
) -> None:
    """RESP-RULE-02"""
    with pytest.raises(AgentBadResponseError):
        read_result(200, raw)


@pytest.mark.parametrize("status", [400, 404, 409, 500])
def test_RESP_RULE_03_Problem_Details_は_code_と_detail_をそのまま通す(
    status: int,
) -> None:
    """RESP-RULE-03"""
    with pytest.raises(AgentProblemError) as caught:
        read_result(
            status,
            body(
                {
                    "type": "about:blank",
                    "title": "t",
                    "status": status,
                    "code": "screen_unavailable",
                    "detail": "ロック中",
                }
            ),
        )
    assert (caught.value.code, caught.value.detail) == (
        "screen_unavailable",
        "ロック中",
    )


@pytest.mark.parametrize(
    "raw",
    [
        pytest.param(b"<html>", id="JSON でない"),
        pytest.param(body(["x"]), id="object でない"),
        pytest.param(body({"detail": "x"}), id="code がない"),
        pytest.param(body({"code": "Bad-Code"}), id="code が snake_case でない"),
        pytest.param(body({"code": "x", "detail": 3}), id="detail が文字でない"),
    ],
)
def test_RESP_RULE_04_400_以上でも_Problem_Details_でなければ_agent_bad_response(
    raw: bytes,
) -> None:
    """RESP-RULE-04"""
    with pytest.raises(AgentBadResponseError):
        read_result(404, raw)


@pytest.mark.parametrize("status", [100, 201, 204, 302])
def test_RESP_RULE_05_200_でも_400_以上でもない状態コードは_agent_bad_response(
    status: int,
) -> None:
    """RESP-RULE-05"""
    with pytest.raises(AgentBadResponseError):
        read_result(status, body({"result": PNG}))
