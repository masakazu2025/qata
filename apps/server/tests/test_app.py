"""HTTP の口。本物の uvicorn で立て、MCP のクライアントからつなぐ。

図や表は docs/design/mcp-endpoint.md（EP）と、Streamable HTTP を通した
take_screenshot は docs/design/take-screenshot.md（SHOT）。
"""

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

ACCEPT = {"Accept": "application/json, text/event-stream"}
LIST = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}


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


# ---- Streamable HTTP を通した呼び出し ----


@pytest.mark.anyio
async def test_take_screenshot_over_streamable_http(mcp_url: str):
    """EP-SEQ-01、EP-COMB-01、EP-ROUTE-01、SHOT-SEQ-01：同じ端末から呼ぶと、画像が返る。"""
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
    """EP-SEQ-04：initialize の握手から始めるクライアントもつなげる。"""
    async with Client(mcp_url, mode="legacy") as client:
        result = await client.call_tool("take_screenshot", {})
    assert result.is_error is False


@pytest.mark.anyio
async def test_locked_screen_is_screenshot_failed(locked_mcp_url: str):
    """SHOT-SEQ-02、AGT-COMB-08：ロック中は screenshot_failed と detail。"""
    async with Client(locked_mcp_url) as client:
        result = await client.call_tool("take_screenshot", {})
    assert result.is_error is True
    text = result.content[0]
    assert isinstance(text, TextContent)
    assert text.text == "screenshot_failed\n画面がロックされている"


@pytest.mark.anyio
async def test_agent_not_running_is_agent_unreachable(unreachable_mcp_url: str):
    """SHOT-SEQ-02、AGT-CAUSE-01：qata-agent が起動していなければ agent_unreachable。"""
    async with Client(unreachable_mcp_url) as client:
        result = await client.call_tool("take_screenshot", {})
    assert result.is_error is True
    text = result.content[0]
    assert isinstance(text, TextContent)
    assert text.text.split("\n")[0] == "agent_unreachable"


def test_arguments_over_http_are_invalid_arguments(mcp_url: str):
    """SHOT-CAUSE-01：Streamable HTTP を通しても、SDK は引数を確かめず、道具が断る。"""
    response = httpx.post(
        mcp_url,
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": "take_screenshot", "arguments": {"x": 1}},
        },
        headers=ACCEPT,
    )
    result = response.json()["result"]
    assert result["isError"] is True
    assert result["content"][0]["text"].split("\n")[0] == "invalid_arguments"


# ---- EP-COMB・EP-CAUSE：相手の確かめ ----


@pytest.mark.anyio
async def test_other_host_is_refused(problem_validator: Any):
    """EP-SEQ-02、EP-COMB-03、EP-CAUSE-01：ほかの端末からは 403 の Problem で断る。"""
    app = create_app(AgentClient(transport=fake_agent(agent_handler)))
    transport = httpx.ASGITransport(app=app, client=("192.0.2.10", 50000))
    async with httpx.AsyncClient(
        transport=transport, base_url="http://127.0.0.1:8100"
    ) as c:
        response = await c.post("/mcp", json={})
    assert response.status_code == 403
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    problem_validator.validate(body)
    assert body["code"] == "client_not_allowed"
    assert "127.0.0.1" in body["detail"]


def test_wrong_host_header_is_refused(mcp_url: str):
    """EP-SEQ-03、EP-COMB-02、EP-CAUSE-03

    名前を偽って届く呼び出し（DNS リバインディング）は、SDK が 421 で断る。
    """
    response = httpx.post(
        mcp_url, json=LIST, headers={**ACCEPT, "Host": "evil.example"}
    )
    assert response.status_code == 421
    assert "Invalid Host header" in response.text


@pytest.mark.parametrize("host", ["127.0.0.1", "localhost"])
def test_loopback_host_names_pass(mcp_url: str, host: str):
    """EP-COMB-01：Host が 127.0.0.1・localhost なら通す（ポート付き）。"""
    port = mcp_url.split(":")[2].split("/")[0]
    response = httpx.post(
        mcp_url, json=LIST, headers={**ACCEPT, "Host": f"{host}:{port}"}
    )
    assert response.status_code == 200


@pytest.mark.parametrize(
    ("host", "expected"),
    [
        pytest.param("127.0.0.1", True, id="EP-ADDR-01"),
        pytest.param("127.0.0.2", True, id="EP-ADDR-02"),
        pytest.param("::1", True, id="EP-ADDR-03"),
        pytest.param("::ffff:127.0.0.1", True, id="EP-ADDR-04"),
        pytest.param("192.0.2.10", False, id="EP-ADDR-05"),
        pytest.param("testclient", False, id="EP-ADDR-06"),
        pytest.param(None, False, id="EP-ADDR-07"),
    ],
)
def test_is_loopback(host: str | None, expected: bool):
    """EP-ADDR（番号はパラメータの id）：ループバックの見分け。"""
    assert is_loopback(host) is expected


async def run_middleware(scope: dict[str, Any]) -> tuple[list[dict[str, Any]], bool]:
    reached: list[bool] = []

    async def inner(scope: Scope, receive: Receive, send: Send) -> None:
        reached.append(True)

    async def receive() -> MutableMapping[str, Any]:
        return {"type": f"{scope['type']}.connect"}

    sent: list[dict[str, Any]] = []

    async def send(message: MutableMapping[str, Any]) -> None:
        sent.append(dict(message))

    await LoopbackOnly(inner)(scope, receive, send)
    return sent, bool(reached)


@pytest.mark.anyio
async def test_http_without_client_is_refused():
    """EP-COMB-04：相手が分からない http は、403 で断る。"""
    scope = {"type": "http", "method": "POST", "path": "/mcp", "headers": []}
    sent, reached = await run_middleware(scope)
    assert reached is False
    assert sent[0]["type"] == "http.response.start"
    assert sent[0]["status"] == 403


@pytest.mark.anyio
async def test_websocket_from_loopback_passes():
    """EP-COMB-05：同じ端末からの websocket は通す。"""
    scope = {"type": "websocket", "path": "/mcp", "client": ("127.0.0.1", 50000)}
    sent, reached = await run_middleware(scope)
    assert reached is True
    assert sent == []


@pytest.mark.anyio
async def test_websocket_from_other_host_is_closed():
    """EP-COMB-06、EP-CAUSE-02：ほかの端末からの websocket は、受け入れる前に閉じる。"""
    scope = {"type": "websocket", "path": "/mcp", "client": ("192.0.2.10", 50000)}
    sent, reached = await run_middleware(scope)
    assert reached is False
    assert sent == [{"type": "websocket.close", "code": 1008}]


@pytest.mark.anyio
async def test_websocket_without_client_is_closed():
    """EP-COMB-07：相手が分からない websocket も閉じる。"""
    sent, reached = await run_middleware({"type": "websocket", "path": "/mcp"})
    assert reached is False
    assert sent == [{"type": "websocket.close", "code": 1008}]


@pytest.mark.anyio
async def test_lifespan_passes():
    """EP-COMB-08：lifespan は確かめずに通す。"""
    sent, reached = await run_middleware({"type": "lifespan"})
    assert reached is True


# ---- EP-ROUTE・EP-CAUSE：道とメソッド ----


def test_post_without_accept_is_answered_in_json(mcp_url: str):
    """EP-ROUTE-02：Accept を付けなくても、JSON で返す。"""
    response = httpx.post(mcp_url, json=LIST)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/json")
    assert response.json()["result"]["tools"][0]["name"] == "take_screenshot"


def test_get_opens_an_event_stream(mcp_url: str):
    """EP-ROUTE-03：GET /mcp は、SSE の流れを開く（MCP の SDK のまま）。"""
    with httpx.stream("GET", mcp_url, headers=ACCEPT, timeout=10) as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")


@pytest.mark.parametrize(
    "method",
    [
        pytest.param("DELETE", id="EP-ROUTE-04"),
        pytest.param("PUT", id="EP-ROUTE-05"),
        pytest.param("PATCH", id="EP-ROUTE-05-patch"),
    ],
)
def test_other_methods_on_mcp_are_405(mcp_url: str, method: str):
    """EP-ROUTE-04、EP-ROUTE-05、EP-CAUSE-06

    /mcp のほかのメソッドは、JSON-RPC のエラーで 405。
    """
    response = httpx.request(method, mcp_url, headers=ACCEPT)
    assert response.status_code == 405
    assert response.json()["error"]["code"] == -32600


def assert_problem(
    response: httpx.Response, status: int, code: str, validator: Any
) -> dict[str, Any]:
    assert response.status_code == status
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    validator.validate(body)
    assert body["code"] == code
    assert body["status"] == status
    assert "detail" not in body
    return body


@pytest.mark.parametrize(
    ("method", "path"),
    [
        pytest.param("GET", "/docs", id="EP-ROUTE-06-docs"),
        pytest.param("GET", "/redoc", id="EP-ROUTE-06-redoc"),
        pytest.param("GET", "/openapi.json", id="EP-ROUTE-06"),
        pytest.param("POST", "/docs", id="EP-ROUTE-06-post"),
    ],
)
def test_fastapi_docs_are_not_served(
    mcp_url: str, method: str, path: str, problem_validator: Any
):
    """EP-ROUTE-06：FastAPI の説明の画面は置かない。ない道として 404。"""
    response = httpx.request(method, mcp_url.replace("/mcp", path))
    assert_problem(response, 404, "not_found", problem_validator)


@pytest.mark.parametrize(
    ("method", "path"),
    [
        pytest.param("GET", "/nope", id="EP-ROUTE-08"),
        pytest.param("POST", "/nope", id="EP-ROUTE-08-post"),
        pytest.param("GET", "/", id="EP-ROUTE-08-root"),
        pytest.param("GET", "/mcp/", id="EP-ROUTE-09"),
        pytest.param("POST", "/mcp/", id="EP-ROUTE-09-post"),
    ],
)
def test_unknown_path_is_not_found(
    mcp_url: str, method: str, path: str, problem_validator: Any
):
    """EP-ROUTE-08、EP-ROUTE-09、EP-CAUSE-07：ない道は、共通の not_found（Problem）。

    /mcp/ も、/mcp に転送しない。
    """
    response = httpx.request(
        method, mcp_url.replace("/mcp", path), headers=ACCEPT, json=LIST
    )
    body = assert_problem(response, 404, "not_found", problem_validator)
    assert body["title"] == "Not Found"
    assert "location" not in response.headers


def test_head_unknown_path_is_404_without_body(mcp_url: str):
    """EP-ROUTE-08：HEAD でも 404。本文は付かない。"""
    response = httpx.head(mcp_url.replace("/mcp", "/nope"))
    assert response.status_code == 404
    assert response.content == b""


@pytest.mark.anyio
async def test_wrong_method_elsewhere_is_method_not_allowed(problem_validator: Any):
    """EP-ROUTE-07、EP-CAUSE-08：/mcp のほかの道を、受け付けないメソッドで呼ぶと 405。

    いまは /mcp のほかに道がないので、道を一つ足して確かめる。
    """
    app = create_app(AgentClient(transport=fake_agent(agent_handler)))

    @app.get("/only-get")
    async def only_get() -> dict[str, str]:  # pyright: ignore[reportUnusedFunction]
        return {}

    transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 1234))
    async with httpx.AsyncClient(
        transport=transport, base_url="http://127.0.0.1"
    ) as client:
        response = await client.post("/only-get")
    body = assert_problem(response, 405, "method_not_allowed", problem_validator)
    assert body["title"] == "Method Not Allowed"
    assert set(response.headers["allow"].replace(" ", "").split(",")) >= {"GET"}


def test_body_that_is_not_json_is_parse_error(mcp_url: str):
    """EP-CAUSE-04：本文が JSON として読めなければ、400 の JSON-RPC のエラー。"""
    response = httpx.post(
        mcp_url,
        content=b"{not json",
        headers={**ACCEPT, "content-type": "application/json"},
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == -32700


def test_unknown_method_is_method_not_found(mcp_url: str):
    """EP-CAUSE-05：知らない JSON-RPC のメソッドは -32601。"""
    response = httpx.post(
        mcp_url, json={"jsonrpc": "2.0", "id": 1, "method": "nope/nope"}, headers=ACCEPT
    )
    assert response.status_code == 200
    assert response.json()["error"]["code"] == -32601
