"""REST の再生を始める前の確かめ。

図や表は docs/design/rest-api.md（REST-TYPE・REST-BODY・REST-CHECK・REST-ROUTE-03）。
"""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from starlette.datastructures import Headers

from qata_server.errors import Code, QataError
from qata_server.rest.body import ensure_json_content_type

from ..procedures.fakes import FakeAgent
from .helpers import JSON, build, op, post, ref, save, service

PRESS = op("press_key", key="KeyA")


async def app_with_w(agent: FakeAgent | None = None) -> FastAPI:
    """W はパラメータ text（string）でキーを押し、n（integer）の位置をタップする。"""
    app = build(agent)
    await save(
        app,
        "W",
        op("press_key", key=ref("text")),
        op("tap_screen", x=ref("n"), y=0),
        parameters=[
            {"name": "text", "type": "string"},
            {"name": "n", "type": "integer"},
        ],
    )
    await save(app, "plain", PRESS)
    return app


# ---- REST-TYPE ----


@pytest.mark.parametrize(
    ("values", "accepted"),
    [
        pytest.param(["application/json"], True, id="REST-TYPE-01"),
        pytest.param(["application/json; charset=utf-8"], True, id="REST-TYPE-02"),
        pytest.param(["Application/JSON"], True, id="REST-TYPE-03"),
        pytest.param(["text/plain"], False, id="REST-TYPE-04"),
        pytest.param(
            ["application/x-www-form-urlencoded"], False, id="REST-TYPE-04-form"
        ),
        pytest.param(
            ["multipart/form-data; boundary=x"], False, id="REST-TYPE-04-multipart"
        ),
        pytest.param([], False, id="REST-TYPE-05"),
        pytest.param([""], False, id="REST-TYPE-05-empty"),
        pytest.param(["application/problem+json"], False, id="REST-TYPE-06"),
        pytest.param(["application/jsonx"], False, id="REST-TYPE-06-x"),
        pytest.param(["application/json, text/plain"], False, id="REST-TYPE-06-two"),
        pytest.param(["application/json", "text/plain"], False, id="REST-TYPE-07"),
    ],
)
def test_content_type(values: list[str], accepted: bool):
    """Content-Type の受け付け方（番号は id）。"""
    headers = Headers(raw=[(b"content-type", value.encode()) for value in values])
    if accepted:
        ensure_json_content_type(headers)
        return
    with pytest.raises(QataError) as info:
        ensure_json_content_type(headers)
    assert info.value.code == Code.UNSUPPORTED_MEDIA_TYPE


# ---- REST-BODY ----


@pytest.mark.anyio
@pytest.mark.parametrize(
    "body",
    [
        pytest.param(b"{}", id="REST-BODY-01"),
        pytest.param(b'{"values": {}}', id="REST-BODY-02-empty"),
    ],
)
async def test_body_without_values(body: bytes):
    """REST-ROUTE-03：values は省いてよい（番号は id）。"""
    app = await app_with_w()
    response = await post(app, "plain", body)
    assert response.json()["outcome"] == "completed"


@pytest.mark.anyio
@pytest.mark.parametrize(
    "body",
    [
        pytest.param(b'{"values": {"text": "KeyA", "n": 1.0}}', id="REST-BODY-02"),
        pytest.param(
            b'{"values": {"text": "' + b"a" * 500 + b'", "n": 1}}',
            id="REST-BODY-02-500",
        ),
    ],
)
async def test_accepted_values(body: bytes):
    """受け付ける値の境界。1.0 は整数（番号は id）。"""
    app = await app_with_w()
    response = await post(app, "W", body)
    assert response.status_code == 200


@pytest.mark.anyio
@pytest.mark.parametrize(
    "body",
    [
        pytest.param(b"", id="REST-BODY-03-empty"),
        pytest.param(b"{not json", id="REST-BODY-03"),
        pytest.param(b'{"values": "\xff"}', id="REST-BODY-03-utf8"),
        pytest.param(b"[]", id="REST-BODY-04"),
        pytest.param(b'"a"', id="REST-BODY-04-text"),
        pytest.param(b"null", id="REST-BODY-04-null"),
        pytest.param(b'{"SECRET9": 1}', id="REST-BODY-05"),
        pytest.param(b'{"values": null}', id="REST-BODY-06"),
        pytest.param(b'{"values": []}', id="REST-BODY-06-list"),
        pytest.param(b'{"values": {"Bad": 1}}', id="REST-BODY-07"),
        pytest.param(b'{"values": {"n": 1.5}}', id="REST-BODY-08"),
        pytest.param(b'{"values": {"n": true}}', id="REST-BODY-08-bool"),
        pytest.param(b'{"values": {"n": null}}', id="REST-BODY-08-null"),
        pytest.param(
            b'{"values": {"n": {"parameter": "n"}}}', id="REST-BODY-08-reference"
        ),
        pytest.param(
            b'{"values": {"text": "' + b"S" * 501 + b'"}}', id="REST-BODY-08-long"
        ),
        pytest.param(b"[" * 100_000, id="REST-BODY-09"),
    ],
)
async def test_bad_body(body: bytes):
    """REST-CAUSE-02：本文の形の誤りは 400。中身は載せない（番号は id）。"""
    agent = FakeAgent()
    app = await app_with_w(agent)
    response = await post(app, "W", body)
    assert response.status_code == 400
    assert response.json()["code"] == "invalid_arguments"
    assert "SECRET9" not in response.text
    assert "SSSS" not in response.text
    assert agent.calls == []


# ---- REST-CHECK ----

OK_VALUES = b'{"values": {"text": "KeyA", "n": 1}}'
TEXT = {"content-type": "text/plain"}


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("running", "name", "headers", "body", "status", "code"),
    [
        pytest.param(
            True, "NoSuch", TEXT, b"[]", 415, "unsupported_media_type",
            id="REST-CHECK-01",
        ),
        pytest.param(
            True, "NoSuch", JSON, b"[]", 400, "invalid_arguments", id="REST-CHECK-02"
        ),
        pytest.param(
            True, "NoSuch", JSON, b"{}", 409, "procedure_running", id="REST-CHECK-03"
        ),
        pytest.param(
            True, "W", JSON, b"{}", 409, "procedure_running",
            id="REST-CHECK-03-mismatch",
        ),
        pytest.param(
            False, "NoSuch", JSON, b"{}", 404, "procedure_not_found",
            id="REST-CHECK-04",
        ),
        pytest.param(
            False, "W", JSON, b"{}", 422, "procedure_values_mismatch",
            id="REST-CHECK-05",
        ),
    ],
)  # fmt: skip
async def test_refusals_in_order(  # noqa: PLR0913, PLR0917  表の一行をそのまま受ける
    running: bool,
    name: str,
    headers: dict[str, str],
    body: bytes,
    status: int,
    code: str,
):
    """REST-SEQ-02：当たった最初のものだけを返し、再生中を作らない（番号は id）。"""
    agent = FakeAgent()
    app = await app_with_w(agent)
    playback = service(app).playback
    if running:
        with playback.begin("long"):
            response = await post(app, name, body, headers)
            assert playback.is_running  # 断った呼び出しは、再生中を解かない
    else:
        response = await post(app, name, body, headers)
    assert (response.status_code, response.json()["code"]) == (status, code)
    assert response.headers["content-type"] == "application/problem+json"
    assert not playback.is_running
    assert agent.calls == []


@pytest.mark.anyio
async def test_running_and_mismatch_details():
    """REST-CHECK-03、REST-CHECK-05、REST-CAUSE-01、REST-CAUSE-03、REST-CAUSE-05

    detail は、再生中の手順の名前と、合わないパラメータの名前。渡した値は書かない。
    """
    app = await app_with_w()
    with service(app).playback.begin("long"):
        running = await post(app, "W")
    assert running.json()["detail"] == (
        "手順 long を再生している。再生が終わってから呼び直す"
    )
    wrong = await post(app, "W", b'{"values": {"n": "SECRET9", "other": 777888}}')
    detail = wrong.json()["detail"]
    for word in ("text", "n", "other", "足りない", "種類が違う", "余る"):
        assert word in detail
    assert "SECRET9" not in wrong.text
    assert "777888" not in wrong.text
    unsupported = await post(app, "W", headers=TEXT)
    assert unsupported.json()["detail"] == "Content-Type は application/json にする"


@pytest.mark.anyio
async def test_completed_without_images():
    """REST-CHECK-06、REST-RUN-01：最後まで実行できた。撮っていなければ空の並び。"""
    agent = FakeAgent()
    app = await app_with_w(agent)
    response = await post(app, "W", OK_VALUES)
    assert response.status_code == 200
    assert response.json() == {
        "outcome": "completed",
        "procedure_name": "W",
        "operation_count": 2,
        "images": [],
    }
    assert agent.calls == [("key", "KeyA"), ("tap", 1, 0)]
    assert not service(app).playback.is_running
