"""HTTP の口。本物の uvicorn で立て、MCP のクライアントからつなぐ。

図や表は docs/design/mcp-endpoint.md（EP-SEQ・EP-ROUTE）と、Streamable HTTP を通した
ツールは docs/design/ の take-screenshot.md（SHOT）・press-key.md（KEY）・
tap-screen.md（TAP）。
"""

from __future__ import annotations

import base64
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
from mcp import Client
from mcp.types import ImageContent, TextContent

from qata_server.agent import AgentClient
from qata_server.app import create_app

from .conftest import (
    ACCEPT,
    LIST,
    agent_handler,
    fake_agent,
    free_port,
    png_bytes,
    serve,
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
    assert "take_screenshot" in [tool.name for tool in tools]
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


@pytest.mark.anyio
async def test_press_key_over_streamable_http(mcp_url: str):
    """KEY-SEQ-01、KEY-FORM-01、EP-SEQ-01：press_key を呼ぶと、押したことが返る。"""
    async with Client(mcp_url) as client:
        result = await client.call_tool("press_key", {"key": "Enter"})
    assert result.is_error is False
    text = result.content[0]
    assert isinstance(text, TextContent)
    assert text.text == "キー Enter を押した"


@pytest.mark.anyio
async def test_press_key_on_locked_screen_is_input_failed(locked_mcp_url: str):
    """KEY-SEQ-02、KEY-CAUSE-02、AGT-PRESS-06：ロック中は input_failed と detail。"""
    async with Client(locked_mcp_url) as client:
        result = await client.call_tool("press_key", {"key": "KeyA"})
    assert result.is_error is True
    text = result.content[0]
    assert isinstance(text, TextContent)
    assert text.text == "input_failed\n画面がロックされている"


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("arguments", "code"),
    [
        pytest.param({}, "invalid_arguments", id="KEY-ARGS-02-http"),
        pytest.param({"key": "Ctrl"}, "invalid_arguments", id="KEY-ARGS-04-http"),
        pytest.param({"key": "keya"}, "invalid_arguments", id="KEY-ARGS-04-case"),
        pytest.param(
            {"key": "KeyA", "x": 1}, "invalid_arguments", id="KEY-ARGS-01-http"
        ),
        pytest.param({"key": "KeyA"}, "agent_unreachable", id="KEY-CAUSE-03-http"),
    ],
)
async def test_press_key_without_agent(
    unreachable_mcp_url: str, arguments: dict[str, object], code: str
):
    """KEY-SEQ-03、KEY-CAUSE-01、KEY-CAUSE-03、AGT-CAUSE-01

    qata-agent が止まっていても、引数の誤りは invalid_arguments で断る。
    正しい引数なら agent_unreachable。
    """
    async with Client(unreachable_mcp_url) as client:
        result = await client.call_tool("press_key", arguments)
    assert result.is_error is True
    text = result.content[0]
    assert isinstance(text, TextContent)
    assert text.text.split("\n")[0] == code


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("url", "arguments", "expected"),
    [
        pytest.param(
            "mcp_url", {"x": 120, "y": 45}, "位置 (120, 45) をタップした",
            id="TAP-SEQ-01-http",
        ),
        pytest.param(
            "mcp_url", {"x": 1920, "y": 0},
            "position_out_of_screen\n受け付ける範囲は 0 ≤ x < 1920、0 ≤ y < 1080",
            id="TAP-CAUSE-03-http",
        ),
        pytest.param(
            "locked_mcp_url", {"x": 0, "y": 0},
            "input_failed\n画面がロックされている",
            id="TAP-CAUSE-02-http",
        ),
    ],
)  # fmt: skip
async def test_tap_screen_over_streamable_http(
    request: pytest.FixtureRequest,
    url: str,
    arguments: dict[str, object],
    expected: str,
):
    """TAP-SEQ-01、TAP-SEQ-02、TAP-LIST-01、AGT-TAP-09、AGT-TAP-06、EP-SEQ-01

    契約のとおりに答える偽の qata-agent で、タップ・画面の外・ロック中を通す。
    """
    async with Client(request.getfixturevalue(url)) as client:
        tools = (await client.list_tools()).tools
        result = await client.call_tool("tap_screen", arguments)
    assert {"take_screenshot", "press_key", "tap_screen"} <= {t.name for t in tools}
    assert result.is_error is (expected != "位置 (120, 45) をタップした")
    text = result.content[0]
    assert isinstance(text, TextContent)
    assert text.text == expected


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("arguments", "code"),
    [
        pytest.param({"y": 0}, "invalid_arguments", id="TAP-ARGS-02-http-x"),
        pytest.param({"x": 0}, "invalid_arguments", id="TAP-ARGS-02-http-y"),
        pytest.param({"x": -1, "y": 0}, "invalid_arguments", id="TAP-ARGS-04-http"),
        pytest.param({"x": 1.5, "y": 0}, "invalid_arguments", id="TAP-ARGS-03-http"),
        pytest.param({"x": "10", "y": 0}, "invalid_arguments", id="TAP-ARGS-03-text"),
        pytest.param(
            {"x": 0, "y": 0, "z": 1}, "invalid_arguments", id="TAP-ARGS-01-http"
        ),
        pytest.param({"x": 0, "y": 0}, "agent_unreachable", id="TAP-CAUSE-04-http"),
    ],
)
async def test_tap_screen_without_agent(
    unreachable_mcp_url: str, arguments: dict[str, object], code: str
):
    """TAP-SEQ-03、TAP-CAUSE-01、TAP-CAUSE-04、AGT-CAUSE-01

    qata-agent が止まっていても、引数の誤りは invalid_arguments で断る。
    正しい引数なら agent_unreachable（受け入れ条件の 2・3）。
    """
    async with Client(unreachable_mcp_url) as client:
        result = await client.call_tool("tap_screen", arguments)
    assert result.is_error is True
    text = result.content[0]
    assert isinstance(text, TextContent)
    assert text.text.split("\n")[0] == code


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


# ---- EP-ROUTE・EP-CAUSE：道とメソッド ----


def test_post_without_accept_is_answered_in_json(mcp_url: str):
    """EP-ROUTE-02：Accept を付けなくても、JSON で返す。"""
    response = httpx.post(mcp_url, json=LIST)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/json")
    names = [tool["name"] for tool in response.json()["result"]["tools"]]
    assert "take_screenshot" in names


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
    async def only_get() -> dict[str, str]:  # pyright: ignore[reportUnusedFunction]  デコレーターでパスに登録するだけで、名前では呼ばない
        return {}

    transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 1234))
    async with httpx.AsyncClient(
        transport=transport, base_url="http://127.0.0.1:8100"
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
