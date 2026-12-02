"""REST のテストの共通の部分。画面もソケットも使わず、ASGI で組み立てた app を呼ぶ。"""

from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import httpx
from fastapi import FastAPI
from sqlalchemy import Engine, text

from qata_server.app import create_app
from qata_server.db import open_database
from qata_server.operations.key_names import key_names
from qata_server.procedures.definition import parse_procedure
from qata_server.procedures.service import ProcedureService

from ..procedures.fakes import FakeAgent

BASE = "http://127.0.0.1:8100"
JSON = {"content-type": "application/json"}


def build(
    agent: FakeAgent | None = None,
    engine: Engine | None = None,
    web_dir: Path | None = None,
) -> FastAPI:
    return create_app(
        agent if agent is not None else FakeAgent(),
        engine if engine is not None else open_database(None),
        web_dir=web_dir,
    )


def service(app: FastAPI) -> ProcedureService:
    return app.state.procedures


@asynccontextmanager
async def client(
    app: FastAPI, address: str = "127.0.0.1", base_url: str = BASE
) -> AsyncGenerator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app, client=(address, 50000))
    async with httpx.AsyncClient(transport=transport, base_url=base_url) as found:
        yield found


def op(operation: str, **arguments: Any) -> dict[str, Any]:
    return {"operation": operation, "arguments": arguments}


def ref(name: str) -> dict[str, str]:
    return {"parameter": name}


SHOT = op("take_screenshot")


async def save(
    app: FastAPI, name: str, *operations: dict[str, Any], **others: Any
) -> None:
    arguments = {"name": name, "operations": list(operations), **others}
    procedure = parse_procedure("create_procedure", arguments, key_names())
    await service(app).create(procedure)


def break_stored(engine: Engine, name: str) -> None:
    """保存した手順を、読めない形に書き換える。"""
    with engine.begin() as connection:
        connection.execute(
            text("UPDATE procedures SET operations = 'x' WHERE name = :name"),
            {"name": name},
        )


async def post(
    app: FastAPI, name: str, content: bytes = b"{}", headers: Any = JSON
) -> httpx.Response:
    async with client(app) as http:
        return await http.post(
            f"/api/procedures/{name}/runs", content=content, headers=headers
        )
