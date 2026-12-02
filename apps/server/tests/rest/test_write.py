"""REST で手順を作る・直す・名前を直す・消すのが、通るとき。

図や表は docs/design/rest-write.md（REST-NEW・REST-PUT・REST-PATCH・REST-DEL・
REST-RESP）と rest-api.md（REST-ROUTE・REST-TYPE）。
"""

from __future__ import annotations

import json
from typing import Any

import pytest

from ..procedures.fakes import FakeAgent
from .helpers import JSON, SHOT, build, op, ref, save, service
from .write_helpers import BASE_PATH, doc, path, send, state, summary, tool

ODD_NAME = "メモ帳 #1 ?50%"
WAIT = op("wait", milliseconds=100)
FULL = doc(
    "R",
    op("wait", milliseconds=ref("ms")),
    op("call_procedure", name="A"),
    description="作った",
    parameters=[{"name": "ms", "type": "integer", "description": "待つ時間"}],
)


@pytest.mark.anyio
async def test_create_is_the_same_as_the_tool():
    """REST-ROUTE-08、REST-NEW-08、REST-RESP-01、REST-RESP-04、REST-WSEQ-01

    201 と一覧の一行の形。Location はない。保存した中身は create_procedure と同じ。
    """
    rest, mcp = build(), build()
    for app in (rest, mcp):
        await save(app, "A", SHOT)
    response = await send(rest, "POST", BASE_PATH, FULL)
    await tool(mcp, "create_procedure", FULL)
    assert response.status_code == 201
    assert response.json() == summary("R", 2, "作った")
    assert "location" not in response.headers
    assert await state(rest) == await state(mcp)
    assert response.json() in [
        {
            "name": one.name,
            "description": one.description,
            "operation_count": one.operation_count,
        }
        for one in await service(rest).list()
    ]


@pytest.mark.anyio
async def test_update_replaces_the_contents():
    """REST-ROUTE-09、REST-PUT-08、REST-RESP-01、REST-RESP-04

    省いた description・parameters は、ない手順になる。update_procedure と同じ中身。
    """
    rest, mcp = build(), build()
    for app in (rest, mcp):
        await save(app, "A", SHOT)
        await send(app, "POST", BASE_PATH, FULL)
    new = doc("R", SHOT)
    response = await send(rest, "PUT", path("R"), new)
    await tool(mcp, "update_procedure", new)
    assert (response.status_code, response.json()) == (200, summary("R"))
    assert await state(rest) == await state(mcp)
    assert (await service(rest).get("R")).as_document() == new


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("new_name", "after"),
    [
        pytest.param("W", ["C", "W"], id="REST-PATCH-06"),
        pytest.param("R 改", ["C", "R 改"], id="REST-PATCH-07"),
        pytest.param(".", [".", "C"], id="REST-RESP-02-dot"),
        pytest.param("..", ["..", "C"], id="REST-RESP-02-dots"),
    ],
)
async def test_rename(new_name: str, after: list[str]):
    """名前だけを直し、呼んでいる手順の呼び出しは切れない（番号は id）。"""
    app = build()
    await save(app, "W", WAIT, WAIT, description="説明")
    await save(app, "C", op("call_procedure", name="W"))
    response = await send(app, "PATCH", path("W"), {"name": new_name})
    assert response.status_code == 200
    assert response.json() == summary(new_name, 2, "説明")
    assert [one["name"] for one in await state(app)] == after
    caller = await service(app).get("C")
    assert caller.operations[0]["arguments"] == {"name": new_name}


@pytest.mark.anyio
@pytest.mark.parametrize(
    "name",
    [
        pytest.param(".", id="REST-RESP-02-create-dot"),
        pytest.param("..", id="REST-RESP-02-create-dots"),
    ],
)
async def test_create_dot_names(name: str):
    """パスで指せない名前も、作ることは受け付ける（番号は id）。"""
    app = build()
    response = await send(app, "POST", BASE_PATH, doc(name))
    assert (response.status_code, response.json()) == (201, summary(name))


@pytest.mark.anyio
async def test_encoded_names():
    """REST-RESP-03：記号や日本語の名前を、パーセントエンコードして指す。"""
    app = build()
    await save(app, ODD_NAME, SHOT)
    put = await send(app, "PUT", path(ODD_NAME), doc(ODD_NAME, description="記号"))
    patched = await send(app, "PATCH", path(ODD_NAME), {"name": f"{ODD_NAME} 改"})
    gone = await send(app, "DELETE", path(ODD_NAME))
    deleted = await send(app, "DELETE", path(f"{ODD_NAME} 改"))
    assert (put.status_code, patched.status_code) == (200, 200)
    assert (gone.status_code, deleted.status_code) == (404, 204)
    assert await state(app) == []


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("headers", "content"),
    [
        pytest.param({}, None, id="REST-DEL-04"),
        pytest.param({"content-type": "text/plain"}, b"x", id="REST-DEL-05"),
        pytest.param(JSON, b"{", id="REST-TYPE-09"),
    ],
)
async def test_delete(headers: dict[str, str], content: bytes | None):
    """REST-ROUTE-10：204 で本文なし。本文と Content-Type は見ない（番号は id）。"""
    app = build()
    await save(app, "W", SHOT)
    response = await send(app, "DELETE", path("W"), content=content, headers=headers)
    assert (response.status_code, response.content) == (204, b"")
    assert await state(app) == []


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("method", "url", "body"),
    [
        pytest.param("POST", BASE_PATH, doc("N"), id="REST-TYPE-08-post"),
        pytest.param("PUT", path("W"), doc("W"), id="REST-TYPE-08-put"),
        pytest.param("PATCH", path("W"), {"name": "N"}, id="REST-TYPE-08-patch"),
    ],
)
async def test_content_type_of_writes(method: str, url: str, body: dict[str, Any]):
    """本文を受けるメソッドは、Content-Type を同じ決まりで見る（番号は id）。"""
    app = build(FakeAgent())
    await save(app, "W", SHOT)
    before = await state(app)
    content = json.dumps(body).encode()
    for headers in ({}, {"content-type": "text/plain"}):
        refused = await send(app, method, url, content=content, headers=headers)
        assert refused.status_code == 415
        assert refused.json()["code"] == "unsupported_media_type"
    assert await state(app) == before
    typed = {"content-type": "Application/JSON; charset=utf-8"}
    accepted = await send(app, method, url, content=content, headers=typed)
    assert accepted.is_success


@pytest.mark.anyio
async def test_large_body_is_accepted():
    """REST-JSON-08、REST-WCAUSE-14：本文の大きさでは断らない。"""
    content = b" " * (2 * 1024 * 1024) + json.dumps(doc("N")).encode()
    response = await send(build(), "POST", BASE_PATH, content=content)
    assert response.status_code == 201
