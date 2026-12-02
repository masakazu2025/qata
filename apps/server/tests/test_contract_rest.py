"""REST の応答とエンドポイントが、契約（contracts/qata-server/openapi.yaml）のとおりか。

応答を、契約の JSON Schema で確かめる（図や表の番号は付けない）。
"""

from __future__ import annotations

import json
from typing import Any

import pytest
import yaml
from fastapi.routing import APIRoute
from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012

from qata_server.errors import HTTP_PROBLEMS, Code, QataError
from qata_server.rest.procedure_writes import router as write_router
from qata_server.rest.procedures import router

from .conftest import CONTRACTS
from .procedures.fakes import FakeAgent
from .rest.helpers import SHOT, build, client, op, ref, save, service

ROOT_ID = "https://github.com/masakazu2025/qata/contracts/"
OPENAPI_ID = f"{ROOT_ID}qata-server/openapi.yaml"


def openapi() -> dict[str, Any]:
    text = (CONTRACTS / "qata-server" / "openapi.yaml").read_text(encoding="utf-8")
    return yaml.safe_load(text)


def registry() -> Registry[Any]:
    resources = [(OPENAPI_ID, Resource(contents=openapi(), specification=DRAFT202012))]
    for file in (CONTRACTS / "schemas").glob("*.json"):
        schema = json.loads(file.read_text(encoding="utf-8"))
        resources.append(
            (schema["$id"], Resource(contents=schema, specification=DRAFT202012))
        )
    return Registry[Any]().with_resources(resources)  # pyright: ignore[reportUnknownMemberType]  referencing の型の宣言が不完全


def validate(ref_to: str, value: object) -> None:
    validator = Draft202012Validator({"$ref": ref_to}, registry=registry())
    validator.validate(value)  # pyright: ignore[reportUnknownMemberType]  jsonschema の型の宣言が不完全


def component(name: str) -> str:
    return f"{OPENAPI_ID}#/components/schemas/{name}"


def test_paths_and_methods():
    """実装したパスとメソッドが、契約にある（契約が先に足されても落ちない）。"""
    ours = {
        (route.path, method.lower())
        for route in [*router.routes, *write_router.routes]
        if isinstance(route, APIRoute)
        for method in route.methods or set[str]()
    }
    theirs = {
        (path, method)
        for path, item in openapi()["paths"].items()
        for method in item
        if method != "parameters"
    }
    assert ours
    assert ours <= theirs


def test_statuses_of_codes():
    """code ごとの HTTP の状態が、契約の応答にある。"""
    statuses = {
        status
        for item in openapi()["paths"].values()
        for method, operation in item.items()
        if method != "parameters"
        for status in operation["responses"]
    }
    ours = {str(int(status)) for status, _ in HTTP_PROBLEMS.values()}
    assert ours <= statuses


@pytest.mark.anyio
async def test_read_responses_follow_contract():
    """一覧と中身の応答が、契約の形。"""
    app = build()
    wait = op("wait", milliseconds=ref("ms"))
    parameters = [{"name": "ms", "type": "integer"}]
    await save(app, "W", wait, parameters=parameters, description="説明")
    await save(app, "C", op("call_procedure", name="W", values={"ms": 1}), SHOT)
    async with client(app) as http:
        listed = await http.get("/api/procedures")
        got = [await http.get(f"/api/procedures/{name}") for name in ("W", "C")]
    validate(component("ProcedureList"), listed.json())
    for response in got:
        validate(f"{ROOT_ID}schemas/procedure.schema.json", response.json())


@pytest.mark.anyio
@pytest.mark.parametrize(
    "error",
    [None, QataError(Code.AGENT_UNREACHABLE, "つながらない"), RuntimeError("x")],
)
async def test_run_responses_follow_contract(error: Exception | None):
    """再生の結果と本文が、契約の形。"""
    app = build(FakeAgent(fail_at=2, error=error))
    await save(app, "S", SHOT, SHOT)
    body: dict[str, Any] = {"values": {}}
    validate(component("RunRequest"), body)
    async with client(app) as http:
        response = await http.post("/api/procedures/S/runs", json=body)
    validate(component("RunResult"), response.json())


@pytest.mark.anyio
async def test_problems_follow_contract():
    """エラーの応答が、契約の problem の形。"""
    app = build()
    await save(app, "S", SHOT)
    async with client(app) as http:
        responses = [
            await http.get("/api/procedures/NoSuch"),
            await http.post("/api/procedures/S/runs", content=b"{}"),
            await http.post("/api/procedures/S/runs", json=[]),
            await http.post("/api/procedures/S/runs", json={"values": {"a": 1}}),
            await http.get("/api/procedures", headers={"origin": "null"}),
            await http.get("/api/procedures", headers={"host": "x"}),
        ]
        with service(app).playback.begin("S"):
            responses.append(await http.post("/api/procedures/S/runs", json={}))
    assert [r.status_code for r in responses] == [404, 415, 400, 422, 403, 421, 409]
    for response in responses:
        validate(f"{ROOT_ID}schemas/problem.schema.json", response.json())


@pytest.mark.anyio
async def test_write_responses_follow_contract():
    """作る・直す・名前を直す・消すの本文と応答が、契約の形と状態。"""
    app = build()
    body: dict[str, Any] = {"name": "N", "operations": [SHOT]}
    rename: dict[str, Any] = {"name": "N2"}
    validate(component("RenameRequest"), rename)
    async with client(app) as http:
        saved = [
            await http.post("/api/procedures", json=body),
            await http.put("/api/procedures/N", json=body),
            await http.patch("/api/procedures/N", json=rename),
        ]
        deleted = await http.delete("/api/procedures/N2")
    assert [r.status_code for r in [*saved, deleted]] == [201, 200, 200, 204]
    for response in saved:
        validate(component("ProcedureSummary"), response.json())
    assert deleted.content == b""


@pytest.mark.anyio
async def test_write_problems_follow_contract():
    """作る・直す・名前を直す・消すのエラーが、problem の形で、契約にある状態。"""
    app = build()
    await save(app, "leaf", SHOT)
    await save(app, "S", op("call_procedure", name="leaf"))
    missing = {"name": "N", "operations": [op("call_procedure", name="x")]}
    cycle = {"name": "N", "operations": [op("call_procedure", name="N")]}
    calls: list[tuple[str, str, dict[str, Any]]] = [
        ("post", "/api/procedures", {"json": []}),
        ("post", "/api/procedures", {"json": {"name": "S", "operations": [SHOT]}}),
        ("post", "/api/procedures", {"content": b"{}"}),
        ("post", "/api/procedures", {"json": missing}),
        ("post", "/api/procedures", {"json": cycle}),
        ("put", "/api/procedures/N", {"json": {"name": "N", "operations": [SHOT]}}),
        ("patch", "/api/procedures/x", {"json": {"name": "y"}}),
        ("delete", "/api/procedures/leaf", {}),
    ]
    paths = openapi()["paths"]
    async with client(app) as http:
        for method, url, options in calls:
            response = await http.request(method, url, **options)
            key = url if url == "/api/procedures" else "/api/procedures/{name}"
            assert str(response.status_code) in paths[key][method]["responses"]
            validate(f"{ROOT_ID}schemas/problem.schema.json", response.json())
