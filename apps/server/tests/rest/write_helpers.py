"""REST の作る・直す・名前を直す・消すのテストの共通の部分。"""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

import httpx
from fastapi import FastAPI
from mcp.types import TextContent
from sqlalchemy import Engine, text

from qata_server.app import Backend
from qata_server.mcp.tools import load_tools

from ..procedures.fakes import FakeAgent, make_tables
from .helpers import JSON, SHOT, build, client, op, save, service

BASE_PATH = "/api/procedures"


def path(name: str) -> str:
    return f"{BASE_PATH}/{quote(name, safe='')}"


def doc(name: str, *operations: dict[str, Any], **others: Any) -> dict[str, Any]:
    return {"name": name, "operations": list(operations) or [SHOT], **others}


def summary(name: str, count: int = 1, description: str = "") -> dict[str, Any]:
    return {"name": name, "description": description, "operation_count": count}


async def send(  # noqa: PLR0913  本文の渡し方を呼び方ごとに分ける
    app: FastAPI,
    method: str,
    url: str,
    body: object = None,
    *,
    content: bytes | None = None,
    headers: dict[str, str] | None = None,
) -> httpx.Response:
    """body は JSON にして送る。content はそのまま送る。headers の既定は JSON。"""
    async with client(app) as http:
        if body is not None:
            return await http.request(method, url, json=body, headers=headers)
        return await http.request(
            method, url, content=content, headers=JSON if headers is None else headers
        )


async def state(app: FastAPI) -> list[dict[str, Any]]:
    """保存したすべての手順の中身（名前の順）。"""
    found = await service(app).list()
    return [(await service(app).get(one.name)).as_document() for one in found]


def stored_rows(engine: Engine) -> list[tuple[Any, ...]]:
    """保存先の行そのまま（読めない手順があっても比べられる）。"""
    with engine.connect() as connection:
        rows = connection.execute(text("SELECT * FROM procedures ORDER BY name"))
        return [tuple(row) for row in rows]


async def tool(app: FastAPI, name: str, arguments: dict[str, Any]) -> str:
    """同じ app の中身を、MCP のツールで呼んだ結果の文字。断りは QataError。"""
    backend = Backend(FakeAgent(), service(app), make_tables())
    result = await load_tools()[name].call(backend, arguments)
    content = result.content[0]
    assert isinstance(content, TextContent)
    return content.text


PARAMETERS = [{"name": "ms", "type": "integer"}]


async def saved(engine: Engine | None = None) -> FastAPI:
    """W（パラメータ ms）、W を呼ぶ C、操作 100 個の H。"""
    app = build(engine=engine)
    wait = op("wait", milliseconds={"parameter": "ms"})
    await save(app, "W", wait, parameters=PARAMETERS)
    await save(app, "C", op("call_procedure", name="W", values={"ms": 1}))
    await save(app, "H", *[op("wait", milliseconds=1)] * 100)
    return app


async def refused(
    method: str,
    url: str,
    body: object = None,
    content: bytes | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, str, str]:
    """断られて何も変わらないことを確かめ、状態・code・detail を返す。"""
    app = await saved()
    before = await state(app)
    response = await send(app, method, url, body, content=content, headers=headers)
    assert response.headers["content-type"] == "application/problem+json"
    assert await state(app) == before
    problem = response.json()
    return response.status_code, problem["code"], problem.get("detail", "")
