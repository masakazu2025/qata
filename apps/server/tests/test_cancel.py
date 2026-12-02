"""呼ぶ側が切れた・取り消した。本物の uvicorn で立て、本物の接続を切って確かめる。

図や表は docs/design/playback.md（PLAY-STOP・PLAY-STATE・PLAY-SEQ）。
"""

from __future__ import annotations

import json
import socket
from collections.abc import Iterator

import anyio
import httpx
import pytest
from mcp import Client
from mcp.types import TextContent

from qata_server.agent import AgentClient
from qata_server.app import create_app

from .conftest import ACCEPT, agent_handler, fake_agent, serve

PROCEDURE = {
    "name": "long",
    "operations": [{"operation": "wait", "arguments": {"milliseconds": 30000}}],
}


@pytest.fixture
def url() -> Iterator[str]:
    app = create_app(
        AgentClient("http://127.0.0.1:8000", transport=fake_agent(agent_handler))
    )
    yield from serve(app)


def host_port(url: str) -> tuple[str, int]:
    parts = httpx.URL(url)
    return parts.host, parts.port or 80


def send_run(url: str, request_id: int) -> socket.socket:
    """run_procedure を送り、返りを待たずに接続を開けたままにして返す。"""
    host, port = host_port(url)
    body = json.dumps(
        {
            "jsonrpc": "2.0",
            "id": request_id,
            "method": "tools/call",
            "params": {"name": "run_procedure", "arguments": {"name": "long"}},
        }
    ).encode()
    head = (
        f"POST /mcp HTTP/1.1\r\nHost: {host}:{port}\r\n"
        "Content-Type: application/json\r\n"
        f"Accept: {ACCEPT['Accept']}\r\nContent-Length: {len(body)}\r\n\r\n"
    ).encode()
    sock = socket.create_connection((host, port))
    sock.sendall(head + body)
    return sock


async def first_line(url: str, tool: str = "take_screenshot") -> str:
    async with Client(url) as client:
        result = await client.call_tool(tool, {})
    content = result.content[0]
    return content.text.splitlines()[0] if isinstance(content, TextContent) else "ok"


async def wait_until(url: str, expected: str, seconds: float = 5) -> bool:
    deadline = anyio.current_time() + seconds
    while anyio.current_time() < deadline:
        if await first_line(url) == expected:
            return True
    return False


async def start_playback(url: str, request_id: int = 7) -> socket.socket:
    async with Client(url) as client:
        await client.call_tool("create_procedure", PROCEDURE)
    sock = send_run(url, request_id)
    assert await wait_until(url, "procedure_running", 5)
    return sock


@pytest.mark.anyio
async def test_disconnect_stops_playback(url: str):
    """PLAY-STOP-05、PLAY-STATE-13、PLAY-SEQ-03、PLAY-CAUSE-02：返りを待たずに切れたら、再生を止めて解く。"""
    sock = await start_playback(url)
    sock.close()
    assert await wait_until(url, "ok", 5)  # 30 秒待たずに解ける


@pytest.mark.anyio
async def test_cancel_notification_stops_playback(url: str):
    """PLAY-STOP-06、PLAY-STATE-13、PLAY-CAUSE-03

    取り消しの通知（requestId が再生中の番号）で、再生を止めて解く。
    """
    sock = await start_playback(url, request_id=7)
    note = {
        "jsonrpc": "2.0",
        "method": "notifications/cancelled",
        "params": {"requestId": 7},
    }
    async with httpx.AsyncClient() as http:
        reply = await http.post(url, json=note, headers=ACCEPT)
    assert reply.status_code == 202
    assert await wait_until(url, "ok", 5)
    # 取り消した呼び出しには、SDK と同じ取り消しのエラーを返す（PLAY-STOP-10）
    sock.settimeout(5)
    reply = b""
    while b'"error"' not in reply:
        reply += sock.recv(4096)
    sock.close()
    assert reply.startswith(b"HTTP/1.1 200")
    assert json.loads(reply.split(b"\r\n\r\n", 1)[1])["error"]["code"] == -32800


@pytest.mark.anyio
async def test_disconnect_before_body_is_read_starts_nothing(url: str):
    """PLAY-STOP-11

    本文を読み終える前に切れた POST は、何もせずに終わり、再生は始まらない。
    """
    host, port = host_port(url)
    sock = socket.create_connection((host, port))
    sock.sendall(
        f"POST /mcp HTTP/1.1\r\nHost: {host}:{port}\r\n"
        "Content-Type: application/json\r\nContent-Length: 500\r\n\r\n{".encode()
    )
    sock.close()
    await anyio.sleep(0.3)
    assert await first_line(url) == "ok"


@pytest.mark.anyio
async def test_unrelated_cancel_does_not_stop_playback(url: str):
    """PLAY-STOP-07、PLAY-STATE-14：どの再生の番号にも当たらない通知では、止まらない。再生中でないときの通知は何も起こさない。"""
    async with httpx.AsyncClient() as http:
        note = {"jsonrpc": "2.0", "method": "notifications/cancelled"}
        idle = await http.post(
            url, json={**note, "params": {"requestId": 1}}, headers=ACCEPT
        )
        assert idle.status_code == 202
        sock = await start_playback(url, request_id=7)
        other = await http.post(
            url, json={**note, "params": {"requestId": 99}}, headers=ACCEPT
        )
        assert other.status_code == 202
    await anyio.sleep(0.5)
    assert await first_line(url) == "procedure_running"
    sock.close()


@pytest.mark.anyio
async def test_other_tools_disconnect_does_not_stop_playback(url: str):
    """PLAY-STOP-08

    run_procedure でない呼び出し（断られたものも）が切れても、再生は止まらない。
    """
    sock = await start_playback(url, request_id=7)
    host, port = host_port(url)
    body = json.dumps(
        {
            "jsonrpc": "2.0",
            "id": 7,
            "method": "tools/call",
            "params": {"name": "take_screenshot", "arguments": {}},
        }
    ).encode()
    other = socket.create_connection((host, port))
    other.sendall(
        (
            f"POST /mcp HTTP/1.1\r\nHost: {host}:{port}\r\n"
            f"Content-Type: application/json\r\nAccept: {ACCEPT['Accept']}\r\n"
            f"Content-Length: {len(body)}\r\n\r\n"
        ).encode()
        + body
    )
    other.close()
    await anyio.sleep(0.5)
    assert await first_line(url) == "procedure_running"
    sock.close()
