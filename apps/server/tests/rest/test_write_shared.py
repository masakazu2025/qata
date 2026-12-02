"""REST の保存と、MCP・再生・ほかの保存との関わり、接続が切れたとき、ログ。

図や表は docs/design/rest-write.md（REST-SHARE・REST-WLOG・REST-WCAUSE）。
qata-agent はモック。
"""

from __future__ import annotations

import json
import socket
import time
from collections.abc import Callable
from typing import Any

import anyio
import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import Engine, text

from qata_server.db import open_database
from qata_server.errors import QataError
from qata_server.procedures.model import Procedure
from qata_server.procedures.store import SqlProcedureStore

from ..conftest import serve
from ..procedures.fakes import FakeAgent
from .helpers import SHOT, build, op, save, service
from .write_helpers import BASE_PATH, doc, path, send, state, summary, tool

LogLines = Callable[[], list[str]]


@pytest.mark.anyio
async def test_one_storage_for_both_interfaces():
    """REST-SHARE-01：どちらから作った手順も、もう一方で扱える。"""
    app = build()
    await send(app, "POST", BASE_PATH, doc("R"))
    await tool(app, "update_procedure", doc("R", SHOT, SHOT))
    await tool(app, "rename_procedure", {"name": "R", "new_name": "R2"})
    got = await send(app, "GET", path("R2"))
    assert got.json() == doc("R2", SHOT, SHOT)
    await tool(app, "delete_procedure", {"name": "R2"})
    await tool(app, "create_procedure", doc("M"))
    await send(app, "PUT", path("M"), doc("M", description="直した"))
    await send(app, "PATCH", path("M"), {"name": "M2"})
    read = json.loads(await tool(app, "get_procedure", {"name": "M2"}))
    assert read == doc("M2", description="直した")
    await send(app, "DELETE", path("M2"))
    assert await state(app) == []


@pytest.mark.anyio
async def test_writes_during_playback():
    """REST-SHARE-02：再生中も断らず、再生は始めに読んだ中身と名前で最後まで流す。"""
    agent = FakeAgent()
    app = build(agent)
    await save(app, "L", op("wait", milliseconds=500), SHOT)
    playback = service(app).playback
    results: list[Any] = []

    async def run() -> None:
        results.append(await service(app).run("L"))

    responses: list[httpx.Response] = []
    async with anyio.create_task_group() as tasks:
        tasks.start_soon(run)
        with anyio.fail_after(5):
            while not playback.is_running:  # noqa: ASYNC110  再生が始まる出来事がない
                await anyio.sleep(0.01)
        one = op("wait", milliseconds=1)
        responses += [
            await send(app, "PUT", path("L"), doc("L", one)),
            await send(app, "POST", BASE_PATH, doc("P", one)),
            await send(app, "PATCH", path("L"), {"name": "L2"}),
            await send(app, "DELETE", path("L2")),
        ]
        assert playback.is_running
    assert [r.status_code for r in responses] == [200, 201, 200, 204]
    assert (results[0].name, results[0].operation_count) == ("L", 2)
    assert agent.calls == [("screenshot",)]


def slow(monkeypatch: pytest.MonkeyPatch, method: str) -> None:
    """保存先の読み出しの後を遅くして、ほかの保存が割り込めるようにする。"""
    original = getattr(SqlProcedureStore, method)

    def delayed(self: SqlProcedureStore, *args: Any) -> Any:
        found = original(self, *args)
        time.sleep(0.3)
        return found

    monkeypatch.setattr(SqlProcedureStore, method, delayed)


async def together(*works: Callable[[], Any]) -> list[str]:
    """少しずつずらして同時に呼び、それぞれの結果（通ったら ok、断りは code）。"""
    results = [""] * len(works)

    async def one(index: int) -> None:
        await anyio.sleep(0.05 * index)
        try:
            found = await works[index]()
        except QataError as exc:
            results[index] = str(exc.code)
        else:
            refused = isinstance(found, httpx.Response) and not found.is_success
            results[index] = found.json()["code"] if refused else "ok"

    async with anyio.create_task_group() as tasks:
        for index in range(len(works)):
            tasks.start_soon(one, index)
    return results


async def two_leaves() -> FastAPI:
    app = build()
    await save(app, "A", SHOT)
    await save(app, "B", SHOT)
    return app


A_CALLS_B = doc("A", op("call_procedure", name="B"))
B_CALLS_A = doc("B", op("call_procedure", name="A"))


@pytest.mark.anyio
@pytest.mark.parametrize("second", ["rest", "mcp"])
async def test_no_cycle_from_concurrent_updates(
    monkeypatch: pytest.MonkeyPatch, second: str
):
    """REST-SHARE-03、REST-WCAUSE-15：確かめと保存の間に、ほかの保存を入れない。"""
    app = await two_leaves()
    slow(monkeypatch, "snapshot")
    others = {
        "rest": lambda: send(app, "PUT", path("B"), B_CALLS_A),
        "mcp": lambda: tool(app, "update_procedure", B_CALLS_A),
    }
    got = await together(lambda: send(app, "PUT", path("A"), A_CALLS_B), others[second])
    assert got == ["ok", "procedure_call_cycle"]


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("first", "second", "expected"),
    [
        pytest.param("create", "delete", "procedure_in_use", id="create-then-delete"),
        pytest.param(
            "delete", "create", "procedure_not_found", id="delete-then-create"
        ),
        pytest.param("mcp-create", "delete", "procedure_in_use", id="mcp-then-delete"),
    ],
)
async def test_no_dangling_call(
    monkeypatch: pytest.MonkeyPatch, first: str, second: str, expected: str
):
    """REST-SHARE-04：ない手順への呼び出しはできない。"""
    app = await two_leaves()
    slow(monkeypatch, "snapshot")
    caller = doc("C", op("call_procedure", name="B"))
    works = {
        "create": lambda: send(app, "POST", BASE_PATH, caller),
        "mcp-create": lambda: tool(app, "create_procedure", caller),
        "delete": lambda: send(app, "DELETE", path("B")),
    }
    assert await together(works[first], works[second]) == ["ok", expected]


@pytest.mark.anyio
async def test_rename_answers_with_the_contents_at_the_rename(
    monkeypatch: pytest.MonkeyPatch,
):
    """REST-SHARE-05：読んでから直すまでの間に、ほかの直しを入れない。"""
    app = await two_leaves()
    slow(monkeypatch, "get")
    answers: list[httpx.Response] = []

    async def rename() -> httpx.Response:
        answers.append(await send(app, "PATCH", path("A"), {"name": "A2"}))
        return answers[-1]

    got = await together(
        rename, lambda: tool(app, "update_procedure", doc("A", SHOT, SHOT))
    )
    assert got == ["ok", "procedure_not_found"]
    assert answers[0].json() == summary("A2", 1)
    assert len((await service(app).get("A2")).operations) == 1


def request_head(url: httpx.URL, length: int) -> bytes:
    return (
        f"POST {BASE_PATH} HTTP/1.1\r\nHost: {url.host}:{url.port}\r\n"
        f"Content-Type: application/json\r\nContent-Length: {length}\r\n\r\n"
    ).encode()


async def wait_for(check: Callable[[], bool]) -> None:
    with anyio.fail_after(5):
        while not check():  # noqa: ASYNC110  ログの文字を待つので、待つ出来事がない
            await anyio.sleep(0.02)


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("sent_all", "saved_names"),
    [
        pytest.param(False, [], id="REST-WCAUSE-12"),
        pytest.param(True, ["N"], id="REST-WCAUSE-13"),
    ],
)
async def test_disconnect(
    monkeypatch: pytest.MonkeyPatch,
    log_lines: LogLines,
    sent_all: bool,
    saved_names: list[str],
):
    """本文の途中で切れたら保存せず、送り終えた後で切れても保存する（番号は id）。"""
    original = SqlProcedureStore.insert

    def delayed(self: SqlProcedureStore, procedure: Procedure) -> bool:
        time.sleep(0.3)
        return original(self, procedure)

    monkeypatch.setattr(SqlProcedureStore, "insert", delayed)
    app = build()
    body = json.dumps(doc("N")).encode()
    done = "手順を保存した" if sent_all else "本文を読む前に接続が切れた"
    for url in serve(app):
        parsed = httpx.URL(url)
        sock = socket.create_connection((parsed.host, parsed.port or 80))
        sock.sendall(request_head(parsed, len(body)) + body[: None if sent_all else 3])
        await wait_for(lambda: any("REST が呼ばれた" in x for x in log_lines()))
        sock.close()
        await wait_for(lambda: any(done in x for x in log_lines()))
        assert [one.name for one in await service(app).list()] == saved_names


@pytest.mark.anyio
async def test_log_of_writes(log_lines: LogLines):
    """REST-WLOG-01、REST-WLOG-02、REST-WLOG-04

    operation は MCP のツールの名前。保存の出来事は MCP と同じ。本文は出さない。
    """
    app = build()
    body = doc("N", op("press_key", key="KeyQ"), description="SECRET9")
    await send(app, "POST", BASE_PATH, body)
    await send(app, "PUT", path("N"), body)
    await send(app, "PATCH", path("N"), {"name": "N2"})
    await send(app, "DELETE", path("N2"))
    lines = log_lines()
    for operation, event, procedure in (
        ("create_procedure", "手順を保存した", "N"),
        ("update_procedure", "手順を直した", "N"),
        ("rename_procedure", "手順の名前を直した", "N2"),
        ("delete_procedure", "手順を消した", "N2"),
    ):
        mine = [x for x in lines if f"operation={operation}" in x]
        assert [x for x in mine if "REST が呼ばれた" in x]
        assert [x for x in mine if "REST が結果を返した" in x]
        assert [x for x in mine if f"{event} operation" in x and procedure in x]
    for secret in ("SECRET9", "KeyQ"):
        assert not [x for x in lines if secret in x]


@pytest.mark.anyio
async def test_log_of_refusals(log_lines: LogLines):
    """REST-WLOG-03、REST-WLOG-04：断った code を出し、本文の中身は出さない。"""
    app = build()
    await send(app, "POST", BASE_PATH, doc("N", SHOT, **{"SECRET9": 1}))
    body = doc("N", op("call_procedure", name="Gone"), description="SECRET9")
    await send(app, "POST", BASE_PATH, body)
    lines = log_lines()
    refused = [x for x in lines if "REST がエラーを返した" in x]
    assert [x.rsplit("code=")[1] for x in refused] == [
        "invalid_arguments",
        "procedure_not_found",
    ]
    assert [x for x in lines if "保存の確かめで断った" in x]
    assert not [x for x in lines if "SECRET9" in x]


def read_only(engine: Engine) -> None:
    with engine.connect() as connection:
        connection.execute(text("PRAGMA query_only = ON"))


@pytest.mark.anyio
@pytest.mark.parametrize("interface", ["rest", "mcp"])
async def test_write_failure(log_lines: LogLines, interface: str):
    """REST-WCAUSE-10、REST-WLOG-05：書けなければ何も残さず、ログに値を出さない。"""
    engine = open_database(None)
    app = build(engine=engine)
    read_only(engine)
    body = doc("N", op("press_key", key="KeyQ"), description="SECRET9")
    if interface == "rest":
        response = await send(app, "POST", BASE_PATH, body)
        assert response.status_code == 500
        assert response.json()["code"] == "internal_error"
        assert "detail" not in response.json()
        errors = [x for x in log_lines() if " ERROR " in x]
        assert len(errors) == 1
        assert "Traceback" in errors[0]
    else:
        # MCP のインターフェースが出す例外の文も、同じ接続の設定で伏せる
        with pytest.raises(Exception, match="parameters hidden") as info:
            await tool(app, "create_procedure", body)
        assert "SECRET9" not in str(info.value)
    assert not [x for x in log_lines() if "SECRET9" in x or "KeyQ" in x]
    assert await service(app).list() == []
