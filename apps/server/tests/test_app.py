"""HTTP の口。本物の uvicorn で立て、MCP のクライアントからつなぐ。"""

from __future__ import annotations

import base64
import socket
import threading
import time
from collections.abc import Iterator, MutableMapping
from typing import Any

import httpx
import pytest
import uvicorn
from mcp import Client
from mcp.types import ImageContent, TextContent
from starlette.types import Receive, Scope, Send

from qata_server.agent import AgentClient
from qata_server.app import LoopbackOnly, create_app, is_loopback

from .conftest import fake_agent, png_bytes, png_response, problem_response


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def serve(app: object) -> Iterator[str]:
    port = free_port()
    server = uvicorn.Server(
        uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")  # type: ignore[arg-type]
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not server.started:
        if time.monotonic() > deadline or not thread.is_alive():
            raise RuntimeError("qata-server が起動しない")
        time.sleep(0.02)
    try:
        yield f"http://127.0.0.1:{port}/mcp"
    finally:
        server.should_exit = True
        thread.join(timeout=10)


def agent_handler(request: httpx.Request) -> httpx.Response:
    # 偽の qata-agent。?locked を付けた場所なら、ロック中のエラーを返す
    if "locked" in str(request.url):
        return problem_response("screenshot_failed", 503, "画面がロックされている")
    return png_response()


@pytest.fixture
def mcp_url() -> Iterator[str]:
    yield from serve(
        create_app(
            AgentClient("http://127.0.0.1:8000", transport=fake_agent(agent_handler))
        )
    )


@pytest.fixture
def locked_mcp_url() -> Iterator[str]:
    yield from serve(
        create_app(
            AgentClient(
                "http://127.0.0.1:8000/locked", transport=fake_agent(agent_handler)
            )
        )
    )


@pytest.fixture
def unreachable_mcp_url() -> Iterator[str]:
    yield from serve(create_app(AgentClient(f"http://127.0.0.1:{free_port()}")))


@pytest.mark.anyio
async def test_take_screenshot_over_streamable_http(mcp_url: str):
    async with Client(mcp_url) as client:
        tools = (await client.list_tools()).tools
        result = await client.call_tool("take_screenshot", {})
    assert [tool.name for tool in tools] == ["take_screenshot"]
    assert result.is_error is False
    image = result.content[0]
    assert isinstance(image, ImageContent)
    assert base64.b64decode(image.data) == png_bytes()


@pytest.mark.anyio
async def test_handshake_era_client_can_connect(mcp_url: str):
    async with Client(mcp_url, mode="legacy") as client:
        result = await client.call_tool("take_screenshot", {})
    assert result.is_error is False


@pytest.mark.anyio
async def test_locked_screen_is_screenshot_failed(locked_mcp_url: str):
    async with Client(locked_mcp_url) as client:
        result = await client.call_tool("take_screenshot", {})
    assert result.is_error is True
    text = result.content[0]
    assert isinstance(text, TextContent)
    assert text.text == "screenshot_failed\n画面がロックされている"


@pytest.mark.anyio
async def test_agent_not_running_is_agent_unreachable(unreachable_mcp_url: str):
    async with Client(unreachable_mcp_url) as client:
        result = await client.call_tool("take_screenshot", {})
    assert result.is_error is True
    text = result.content[0]
    assert isinstance(text, TextContent)
    assert text.text.split("\n")[0] == "agent_unreachable"


@pytest.mark.anyio
async def test_other_host_is_refused():
    app = create_app(AgentClient(transport=fake_agent(agent_handler)))
    transport = httpx.ASGITransport(app=app, client=("192.0.2.10", 50000))
    async with httpx.AsyncClient(
        transport=transport, base_url="http://127.0.0.1:8100"
    ) as c:
        response = await c.post("/mcp", json={})
    assert response.status_code == 403
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.json()["code"] == "client_not_allowed"


def test_wrong_host_header_is_refused(mcp_url: str):
    # 名前を偽って届く呼び出し（DNS リバインディング）は、MCP の SDK が断る
    response = httpx.post(
        mcp_url,
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        headers={
            "Host": "evil.example",
            "Accept": "application/json, text/event-stream",
        },
    )
    assert response.status_code in (403, 421)


@pytest.mark.parametrize(
    ("host", "expected"),
    [
        ("127.0.0.1", True),
        ("::1", True),
        ("192.0.2.10", False),
        ("testclient", False),
        (None, False),
    ],
)
def test_is_loopback(host: str | None, expected: bool):
    assert is_loopback(host) is expected


async def run_middleware(scope: dict[str, Any]) -> tuple[list[dict[str, Any]], bool]:
    reached: list[bool] = []

    async def inner(scope: Scope, receive: Receive, send: Send) -> None:
        reached.append(True)

    async def receive() -> MutableMapping[str, Any]:
        return {"type": "websocket.connect"}

    sent: list[dict[str, Any]] = []

    async def send(message: MutableMapping[str, Any]) -> None:
        sent.append(dict(message))

    await LoopbackOnly(inner)(scope, receive, send)
    return sent, bool(reached)


@pytest.mark.anyio
async def test_websocket_from_other_host_is_closed():
    scope = {"type": "websocket", "path": "/mcp", "client": ("192.0.2.10", 50000)}
    sent, reached = await run_middleware(scope)
    assert reached is False
    assert sent == [{"type": "websocket.close", "code": 1008}]


@pytest.mark.anyio
async def test_websocket_from_loopback_passes():
    scope = {"type": "websocket", "path": "/mcp", "client": ("127.0.0.1", 50000)}
    sent, reached = await run_middleware(scope)
    assert reached is True
    assert sent == []


@pytest.mark.anyio
async def test_lifespan_passes():
    sent, reached = await run_middleware({"type": "lifespan"})
    assert reached is True
