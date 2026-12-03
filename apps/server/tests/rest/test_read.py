"""REST の一覧と中身、パスとメソッド。

図や表は docs/design/rest-api.md（REST-ROUTE・REST-GET・REST-SEQ-04）。
"""

from __future__ import annotations

import json
from typing import Any
from urllib.parse import quote

import pytest
from jsonschema.protocols import Validator
from mcp.types import TextContent

from qata_server.app import Backend
from qata_server.db import open_database
from qata_server.mcp.tools import load_tools

from ..procedures.fakes import FakeAgent, make_tables
from .helpers import SHOT, break_stored, build, client, op, ref, save, service

ODD_NAME = "メモ帳 #1 ?50%"
LIST_ALLOW = "GET, POST"
ONE_ALLOW = "GET, PUT, PATCH, DELETE"


async def mcp_text(app: Any, tool: str, arguments: dict[str, Any]) -> Any:
    """同じ app の中身を、MCP のツールで呼んだ結果の文字（JSON）。"""
    backend = Backend(FakeAgent(), service(app), make_tables())
    result = await load_tools()[tool].call(backend, arguments)
    content = result.content[0]
    assert isinstance(content, TextContent)
    return json.loads(content.text)


async def saved_app() -> Any:
    app = build()
    wait = op("wait", milliseconds=ref("ms"))
    parameters = [{"name": "ms", "type": "integer", "description": "待つ時間"}]
    await save(app, "W", wait, parameters=parameters)
    await save(app, "C", op("call_procedure", name="W", values={"ms": 10}), SHOT)
    await save(app, ODD_NAME, SHOT, description="説明")
    return app


@pytest.mark.anyio
async def test_list_is_the_same_as_the_tool():
    """REST-ROUTE-01、REST-GET-01、REST-SEQ-04：一覧は list_procedures と同じ中身。"""
    app = await saved_app()
    async with client(app) as http:
        response = await http.get("/api/procedures")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/json"
    assert response.json() == await mcp_text(app, "list_procedures", {})
    names = [one["name"] for one in response.json()["procedures"]]
    assert names == ["C", "W", ODD_NAME]


@pytest.mark.anyio
async def test_empty_list():
    """REST-GET-02：手順が一つもなければ、空の並び。"""
    async with client(build()) as http:
        response = await http.get("/api/procedures")
    assert response.json() == {"procedures": []}


@pytest.mark.anyio
@pytest.mark.parametrize(
    "name",
    [
        pytest.param("W", id="REST-GET-03-parameters"),
        pytest.param("C", id="REST-GET-03-call"),
        pytest.param(ODD_NAME, id="REST-GET-04"),
    ],
)
async def test_one_is_the_same_as_the_tool(name: str):
    """REST-ROUTE-02：中身は get_procedure と同じ（番号は id）。"""
    app = await saved_app()
    async with client(app) as http:
        response = await http.get(f"/api/procedures/{quote(name, safe='')}")
    assert response.status_code == 200
    assert response.json() == await mcp_text(app, "get_procedure", {"name": name})


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("path", "detail"),
    [
        pytest.param("NoSuch", "手順 NoSuch がない", id="REST-GET-05"),
        pytest.param(
            "%20x", "その名前の手順はない（名前の決まりに合わない）", id="REST-GET-06"
        ),
    ],
)
async def test_missing_procedure(path: str, detail: str, problem_validator: Validator):
    """REST-CAUSE-04：ない名前は procedure_not_found（番号は id）。"""
    async with client(build()) as http:
        response = await http.get(f"/api/procedures/{path}")
    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"
    problem_validator.validate(response.json())
    assert response.json()["code"] == "procedure_not_found"
    assert response.json()["detail"] == detail


@pytest.mark.anyio
async def test_reading_is_not_refused_while_playing():
    """REST-GET-07：再生中でも、一覧と中身は断らない。"""
    app = await saved_app()
    with service(app).playback.begin("W"):
        async with client(app) as http:
            listed = await http.get("/api/procedures")
            got = await http.get("/api/procedures/W")
    assert (listed.status_code, got.status_code) == (200, 200)


@pytest.mark.anyio
@pytest.mark.parametrize("path", ["/api/procedures", "/api/procedures/W"])
async def test_unreadable_stored_procedure(path: str):
    """REST-GET-08、REST-CAUSE-07：保存先が読めなければ internal_error。"""
    engine = open_database(None)
    app = build(engine=engine)
    await save(app, "W", SHOT)
    break_stored(engine, "W")
    async with client(app) as http:
        response = await http.get(path)
    assert response.status_code == 500
    assert response.json()["code"] == "internal_error"
    assert "detail" not in response.json()


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("method", "path", "allow"),
    [
        pytest.param("PUT", "/api/procedures", LIST_ALLOW, id="REST-ROUTE-04-list"),
        pytest.param(
            "DELETE", "/api/procedures", LIST_ALLOW, id="REST-ROUTE-04-list-delete"
        ),
        pytest.param("POST", "/api/procedures/W", ONE_ALLOW, id="REST-ROUTE-04-one"),
        pytest.param("GET", "/api/procedures/W/runs", "POST", id="REST-ROUTE-04-runs"),
        pytest.param(
            "OPTIONS", "/api/procedures/W/runs", "POST", id="REST-ROUTE-04-options"
        ),
        pytest.param(
            "OPTIONS", "/api/procedures", LIST_ALLOW, id="REST-ROUTE-04-options-list"
        ),
        pytest.param(
            "OPTIONS", "/api/procedures/W", ONE_ALLOW, id="REST-ROUTE-04-options-one"
        ),
        pytest.param("HEAD", "/api/procedures", LIST_ALLOW, id="REST-ROUTE-04-head"),
        pytest.param(
            "HEAD", "/api/procedures/W", ONE_ALLOW, id="REST-ROUTE-04-head-one"
        ),
    ],
)
async def test_wrong_method(method: str, path: str, allow: str):
    """REST-ROUTE-04：受け付けないメソッドは 405 と Allow（番号は id）。"""
    async with client(build()) as http:
        response = await http.request(method, path)
    assert response.status_code == 405
    assert response.headers["allow"] == allow
    if method != "HEAD":
        assert response.json()["code"] == "method_not_allowed"


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("method", "path"),
    [
        pytest.param("GET", "/api/nothing", id="REST-ROUTE-05"),
        pytest.param("POST", "/api/nothing", id="REST-ROUTE-05-post"),
        pytest.param("GET", "/api/procedures/", id="REST-ROUTE-06"),
        pytest.param("POST", "/api/procedures/W/runs/", id="REST-ROUTE-06-runs"),
        pytest.param("GET", "/api/procedures/a%2Fb", id="REST-ROUTE-07"),
    ],
)
async def test_unknown_path(method: str, path: str):
    """ないパスは 404 not_found。転送しない（番号は id）。"""
    async with client(build()) as http:
        response = await http.request(method, path)
    assert response.status_code == 404
    assert response.json()["code"] == "not_found"
    assert "location" not in response.headers


@pytest.mark.anyio
async def test_encoded_slash_reaches_another_endpoint():
    """REST-ROUTE-07：デコードした後のパスが、ほかのエンドポイントに当たる。"""
    agent = FakeAgent()
    app = build(agent)
    await save(app, "a", SHOT)
    async with client(app) as http:
        got = await http.get("/api/procedures/a%2Fruns")
        ran = await http.post("/api/procedures/a%2Fruns", json={})
    assert (got.status_code, got.headers["allow"]) == (405, "POST")
    assert (ran.status_code, ran.json()["procedure_name"]) == (200, "a")
    assert agent.calls == [("screenshot",)]
