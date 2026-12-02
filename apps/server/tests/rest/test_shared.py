"""REST と MCP で再生中を分け合う・呼んだ側の接続が切れたら止める。

uvicorn で立て、接続を切って確かめる。qata-agent はモック。
図や表は docs/design/playback.md（PLAY-STATE-15〜・PLAY-STOP-13〜）と
rest-api.md（REST-CAUSE-08・10、REST-LOG-06）。
"""

from __future__ import annotations

import io
import json
import logging
import socket
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Any

import anyio
import httpx
import pytest
from mcp import Client
from mcp.types import TextContent

from qata_server import log

from ..conftest import serve
from ..procedures.fakes import FakeAgent
from .helpers import JSON, SHOT, build, op, save

LONG = op("wait", milliseconds=30000)


@dataclass
class Server:
    base: str
    mcp: str
    agent: FakeAgent
    log: Callable[[], str]


class SlowAgent(FakeAgent):
    """tap が、呼ばれてから 0.5 秒かかる。"""

    async def tap(self, x: int, y: int) -> None:
        await super().tap(x, y)
        await anyio.sleep(0.5)
        self.calls.append(("tap done",))


@pytest.fixture
def server() -> Iterator[Server]:
    agent = SlowAgent()
    app = build(agent)

    async def prepare() -> None:
        await save(app, "L", LONG, SHOT)
        await save(app, "short", op("wait", milliseconds=1))
        await save(app, "tap", op("tap_screen", x=1, y=2), SHOT)

    anyio.run(prepare)
    stream = io.StringIO()
    log.setup(logging.INFO, stream)
    for url in serve(app):
        yield Server(url.removesuffix("/mcp"), url, agent, stream.getvalue)


def send(server: Server, name: str, body: bytes = b"{}", sent: int | None = None):
    """再生の POST を送り、返りを待たずに接続を開けたままにして返す。"""
    url = httpx.URL(server.base)
    head = (
        f"POST /api/procedures/{name}/runs HTTP/1.1\r\n"
        f"Host: {url.host}:{url.port}\r\nContent-Type: application/json\r\n"
        f"Content-Length: {len(body)}\r\n\r\n"
    ).encode()
    sock = socket.create_connection((url.host, url.port or 80))
    sock.sendall(head + body[:sent])
    return sock


async def wait_for(check: Callable[[], bool], seconds: float = 5) -> None:
    with anyio.fail_after(seconds):
        while not check():  # noqa: ASYNC110  ログの文字を待つので、待つ出来事がない
            await anyio.sleep(0.02)


async def tool(server: Server, name: str, arguments: dict[str, Any]) -> str:
    async with Client(server.mcp) as mcp:
        result = await mcp.call_tool(name, arguments)
    content = result.content[0]
    return content.text if isinstance(content, TextContent) else "image"


async def run_rest(server: Server, name: str) -> httpx.Response:
    async with httpx.AsyncClient(base_url=server.base) as http:
        return await http.post(
            f"/api/procedures/{name}/runs", content=b"{}", headers=JSON
        )


async def idle(server: Server) -> None:
    with anyio.fail_after(5):
        while (await tool(server, "take_screenshot", {})) != "image":  # noqa: ASYNC110  外から解けたかを呼んで確かめる
            await anyio.sleep(0.02)


RUNNING = "procedure_running\n手順 L を再生している。再生が終わってから呼び直す"


@pytest.mark.anyio
async def test_playing_over_rest_refuses_both(server: Server):
    """PLAY-STATE-15、PLAY-STATE-16、PLAY-STOP-14

    REST で再生中は、MCP のツールも REST の再生も断る。
    読む REST と、断られた呼び出しが終わっても、再生は止まらない。
    """
    sock = send(server, "L")
    await wait_for(lambda: "手順の再生を始める" in server.log())
    calls: list[tuple[str, dict[str, Any]]] = [
        ("take_screenshot", {}),
        ("press_key", {"key": "KeyA"}),
        ("tap_screen", {"x": 0, "y": 0}),
        ("run_procedure", {"name": "short"}),
    ]
    for name, arguments in calls:
        assert await tool(server, name, arguments) == RUNNING, name
    refused = await run_rest(server, "short")
    assert refused.status_code == 409
    async with httpx.AsyncClient(base_url=server.base) as http:
        assert (await http.get("/api/procedures")).status_code == 200
    assert await tool(server, "take_screenshot", {}) == RUNNING
    assert server.agent.calls == []
    sock.close()


@pytest.mark.anyio
async def test_playing_over_mcp_refuses_rest(server: Server):
    """PLAY-STATE-17：MCP で再生中は、REST の再生を 409 で断る。"""
    async with anyio.create_task_group() as tasks:
        tasks.start_soon(tool, server, "run_procedure", {"name": "L"})
        await wait_for(lambda: "手順の再生を始める" in server.log())
        response = await run_rest(server, "short")
        assert response.status_code == 409
        assert response.json()["detail"].startswith("手順 L を再生している")
        tasks.cancel_scope.cancel()


@pytest.mark.anyio
async def test_released_after_the_result(server: Server):
    """PLAY-STATE-18：結果を返したら、再生中を解く。"""
    response = await run_rest(server, "short")
    assert response.json()["outcome"] == "completed"
    assert await tool(server, "take_screenshot", {}) == "image"


@pytest.mark.anyio
async def test_disconnect_during_wait_stops(server: Server):
    """PLAY-STOP-13、REST-CAUSE-08、REST-CAUSE-10

    wait の途中で切れたら、待つのをやめて、次の操作に進まずに解く。
    """
    sock = send(server, "L")
    await wait_for(lambda: "待つ（30000 ミリ秒）" in server.log())
    sock.close()
    await wait_for(lambda: "取り消しにより再生を止めた" in server.log())
    assert "取り消しにより再生を止めた（0 番目の操作の後）" in server.log()
    assert server.agent.calls == []
    await idle(server)
    assert "REST が再生の結果を返した" not in server.log()


@pytest.mark.anyio
async def test_disconnect_during_agent_call_waits_for_it(server: Server):
    """PLAY-STOP-13：qata-agent を呼んでいる途中なら、終わってから止める。"""
    sock = send(server, "tap")
    await wait_for(lambda: ("tap", 1, 2) in server.agent.calls)
    sock.close()
    await wait_for(lambda: "取り消しにより再生を止めた" in server.log())
    assert server.agent.calls == [("tap", 1, 2), ("tap done",)]
    await idle(server)


@pytest.mark.anyio
async def test_disconnect_before_body_starts_nothing(server: Server):
    """PLAY-STOP-15、REST-LOG-06：本文を読み終える前に切れたら、何も実行しない。"""
    body = json.dumps({"values": {}}).encode()
    sock = send(server, "tap", body, sent=3)
    await wait_for(lambda: "REST が呼ばれた" in server.log())
    sock.close()
    await wait_for(lambda: "本文を読む前に接続が切れた" in server.log())
    assert server.agent.calls == []
    assert "手順の再生を始める" not in server.log()
    assert " ERROR " not in server.log()


@pytest.mark.anyio
async def test_percent_encoded_api_path_is_guarded(server: Server):
    """GUARD-ORDER-06：本物の待ち受けでも、/%61pi は /api として確かめる。"""
    url = httpx.URL(server.base)
    body = (
        "POST /%61pi/procedures/L/runs HTTP/1.1\r\n"
        f"Host: {url.host}:{url.port}\r\nOrigin: http://evil.example\r\n"
        "Content-Type: application/json\r\nConnection: close\r\n"
        "Content-Length: 2\r\n\r\n{}"
    ).encode()
    stream = await anyio.connect_tcp(url.host, url.port or 80)
    reply = b""
    async with stream:
        await stream.send(body)
        with anyio.fail_after(5):
            while b"origin_not_allowed" not in reply:
                reply += await stream.receive()
    assert reply.startswith(b"HTTP/1.1 403")
    assert "手順の再生を始める" not in server.log()
