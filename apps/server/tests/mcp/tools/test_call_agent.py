import logging
from typing import Any

import httpx
import pytest
from mcp.client import Client
from mcp.types import ImageContent, TextContent

from qata_server.agent.client import TIMEOUT_SECONDS, AgentClient
from qata_server.mcp.server import build_server
from tests.conftest import PNG, Recorder, problem

pytestmark = pytest.mark.anyio


def server(rec: Recorder) -> Any:
    return build_server(AgentClient("http://127.0.0.1:8101", transport=rec.transport()))


async def call(rec: Recorder, arguments: dict[str, Any]) -> Any:
    async with Client(server(rec)) as client:
        return await client.call_tool("call_agent", arguments)


def text(result: Any) -> str:
    [block] = result.content
    assert isinstance(block, TextContent)
    return block.text


async def test_ツールは_call_agent_一つで_description_に呼べる機能が書いてある() -> (
    None
):
    """CALL-SEQ-01"""
    async with Client(server(Recorder())) as client:
        tools = (await client.list_tools()).tools
    assert [t.name for t in tools] == ["call_agent"]
    assert "take_screenshot" in (tools[0].description or "")
    assert tools[0].input_schema["required"] == ["function"]


async def test_CALL_SEQ_01_スクリーンショットは_MCP_の画像一つで返る() -> None:
    """CALL-SEQ-01"""
    rec = Recorder()
    result = await call(rec, {"function": "take_screenshot"})
    assert result.content == [
        ImageContent(type="image", data=PNG["data"], mime_type="image/png")
    ]
    assert not result.is_error
    assert rec.requests[0].content == b'{"function":"take_screenshot","arguments":{}}'


async def test_CALL_SEQ_01_機能の名前を知らなくても中身を見ずに_qata_agent_へ渡す() -> (
    None
):
    """CALL-SEQ-01"""
    rec = Recorder()
    await call(rec, {"function": "no_such", "arguments": {"x": {"y": [1]}}})
    assert (
        rec.requests[0].content == b'{"function":"no_such","arguments":{"x":{"y":[1]}}}'
    )


async def test_CALL_SEQ_02_qata_agent_の_code_と_detail_がそのまま結果になる() -> None:
    """CALL-SEQ-02"""
    result = await call(
        Recorder(lambda _r: problem(404, "unknown_function", "知らない")),
        {"function": "x"},
    )
    assert result.is_error
    assert text(result) == "unknown_function\n知らない"


def refuse(request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError("x", request=request)


def garbage(_request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, text="x")


@pytest.mark.parametrize(
    ("handler", "code"),
    [
        pytest.param(
            refuse,
            "agent_unreachable",
            id="CALL-SEQ-03",
        ),
        pytest.param(
            garbage,
            "agent_bad_response",
            id="CALL-SEQ-05",
        ),
    ],
)
async def test_qata_server_自身のエラーは_isError_で一行目が_code(
    handler: Any, code: str
) -> None:
    """CALL-SEQ-03 CALL-SEQ-05"""
    result = await call(Recorder(handler), {"function": "take_screenshot"})
    assert result.is_error
    assert text(result).split("\n")[0] == code


async def test_CALL_SEQ_04_時間切れは_agent_timeout() -> None:
    """CALL-SEQ-04"""
    import asyncio

    class Hang(httpx.AsyncBaseTransport):
        async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
            await asyncio.sleep(30)
            return httpx.Response(200)

    s = build_server(
        AgentClient("http://127.0.0.1:8101", timeout=0.1, transport=Hang())
    )
    async with Client(s) as client:
        result = await client.call_tool("call_agent", {"function": "take_screenshot"})
    assert text(result).split("\n")[0] == "agent_timeout"


@pytest.mark.parametrize(
    "arguments",
    [
        pytest.param({}, id="function がない"),
        pytest.param({"function": 1}, id="function が文字でない"),
        pytest.param(
            {"function": "x", "arguments": []}, id="arguments が object でない"
        ),
        pytest.param({"function": "x", "arguments": "s"}, id="arguments が文字"),
        pytest.param({"function": "x", "arguments": None}, id="arguments が null"),
    ],
)
async def test_CALL_SEQ_06_ツールの引数の形の誤りは_qata_agent_を呼ばず_isError(
    arguments: dict[str, Any],
) -> None:
    """CALL-SEQ-06"""
    rec = Recorder()
    result = await call(rec, arguments)
    assert result.is_error
    assert rec.requests == []
    # ライブラリの文のまま返る。code の行はない（ライブラリを替えたときに気づくため）
    assert text(result).startswith("Error executing tool call_agent:")


async def test_CALL_SEQ_06_JSON_の文字の_arguments_は_object_として受ける() -> None:
    """CALL-SEQ-06（断らない側。ライブラリが文字を JSON として読み直す）"""
    rec = Recorder()
    await call(rec, {"function": "x", "arguments": '{"a":1}'})
    assert rec.requests[0].content == b'{"function":"x","arguments":{"a":1}}'


async def test_CALL_SEQ_06_function_と_arguments_以外の欄は断らず無視する() -> None:
    """CALL-SEQ-06（断らない側）"""
    rec = Recorder()
    result = await call(rec, {"function": "x", "argument": {"a": 1}})
    assert not result.is_error
    assert rec.requests[0].content == b'{"function":"x","arguments":{}}'


async def test_CALL_SEQ_04_待つ時間は全体_60_秒でつなぐのは_10_秒() -> None:
    """CALL-SEQ-04（本物の 60 秒は待たず、要求に付く値を見る）"""
    assert TIMEOUT_SECONDS == 60.0
    rec = Recorder()
    await call(rec, {"function": "x"})
    timeout = rec.requests[0].extensions["timeout"]
    assert timeout["connect"] == 10.0
    assert timeout["read"] is None


async def test_CALL_SEQ_07_予期しない例外は_internal_error_で中の様子を出さない(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """CALL-SEQ-07"""

    def boom(_r: httpx.Request) -> httpx.Response:
        raise RuntimeError("secret-path C:\\x\\y")

    result = await call(Recorder(boom), {"function": "take_screenshot"})
    assert result.is_error
    assert text(result).startswith("internal_error\n")
    assert "secret-path" not in text(result)
    assert "secret-path" in caplog.text  # ログには残す


async def test_ログは受けたことと結果を一行ずつ出し_エラーには_code_が付く(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """CALL-SEQ-02"""
    caplog.set_level(logging.INFO)
    await call(
        Recorder(lambda _r: problem(409, "screen_unavailable")),
        {"function": "take_screenshot"},
    )
    lines = [r.getMessage() for r in caplog.records if r.name.endswith("call_agent")]
    assert lines == [
        "受けた function=take_screenshot",
        "エラーを返す function=take_screenshot",
    ]
