"""道具 take_screenshot。MCP のクライアントから、同じプロセスの中で呼ぶ。

図や表は docs/design/take-screenshot.md。
"""

from __future__ import annotations

import base64

import pytest
from mcp import Client
from mcp.types import CallToolResult, ImageContent, TextContent

from qata_server.errors import Code, ToolFailure
from qata_server.mcp_server import create_mcp_server, take_screenshot

from .conftest import png_bytes

pytestmark = pytest.mark.anyio


class FakeSource:
    def __init__(self, result: bytes | Exception) -> None:
        self.result = result
        self.calls = 0

    async def get_screenshot(self) -> bytes:
        self.calls += 1
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


async def call(
    source: FakeSource, arguments: dict[str, object] | None = None
) -> CallToolResult:
    async with Client(create_mcp_server(source)) as client:
        return await client.call_tool("take_screenshot", arguments or {})


def error_lines(result: CallToolResult) -> list[str]:
    assert result.is_error is True
    assert len(result.content) == 1
    content = result.content[0]
    assert isinstance(content, TextContent)
    return content.text.split("\n")


async def test_lists_take_screenshot():
    """SHOT-LIST-01、SHOT-LIST-02、SHOT-LIST-03

    道具は take_screenshot だけで、形は契約どおり。
    """
    async with Client(create_mcp_server(FakeSource(png_bytes()))) as client:
        tools = (await client.list_tools()).tools
    assert [tool.name for tool in tools] == ["take_screenshot"]
    assert tools[0].description
    assert "全モニター" in tools[0].description
    assert tools[0].input_schema == {
        "type": "object",
        "properties": {},
        "additionalProperties": False,
    }


async def test_returns_one_png_image():
    """SHOT-SEQ-01、SHOT-FORM-01、SHOT-ARGS-02：撮れたら、PNG の画像を一つだけ返す。"""
    source = FakeSource(png_bytes())
    result = await call(source, {})
    assert result.is_error is False
    assert len(result.content) == 1
    image = result.content[0]
    assert isinstance(image, ImageContent)
    assert image.mime_type == "image/png"
    assert base64.b64decode(image.data) == png_bytes()
    assert source.calls == 1


async def test_no_arguments_takes_screenshot():
    """SHOT-ARGS-01：arguments を省いても撮る。"""
    source = FakeSource(png_bytes())
    result = await take_screenshot(source, None)
    assert result.is_error is False
    assert source.calls == 1


@pytest.mark.parametrize(
    "code",
    [
        Code.AGENT_UNREACHABLE,
        Code.AGENT_TIMEOUT,
        Code.AGENT_ERROR,
        Code.SCREENSHOT_FAILED,
    ],
)
async def test_failure_puts_code_on_first_line(code: Code):
    """SHOT-SEQ-02、SHOT-FORM-02、SHOT-CAUSE-03

    一行目に code、二行目から説明をそのまま。
    """
    result = await call(FakeSource(ToolFailure(code, "説明の一行目\n説明の二行目")))
    assert error_lines(result) == [str(code), "説明の一行目", "説明の二行目"]


async def test_unexpected_error_is_internal_error_without_detail():
    """SHOT-SEQ-04、SHOT-FORM-03、SHOT-CAUSE-04：予期しない例外は、説明を付けない。"""
    result = await call(FakeSource(RuntimeError("中の様子 C:\\secret")))
    assert error_lines(result) == ["internal_error"]


@pytest.mark.parametrize(
    ("arguments", "names"),
    [
        pytest.param({"monitor": 1}, "monitor", id="SHOT-ARGS-03-one"),
        pytest.param({"b": 1, "a": None}, "a, b", id="SHOT-ARGS-03-sorted"),
    ],
)
async def test_arguments_are_rejected_without_calling_agent(
    arguments: dict[str, object], names: str
):
    """SHOT-SEQ-03、SHOT-ARGS-03、SHOT-CAUSE-01

    引数があれば、qata-agent を呼ばずに断る。
    """
    source = FakeSource(png_bytes())
    result = await call(source, arguments)
    assert error_lines(result) == [
        "invalid_arguments",
        f"take_screenshot は引数を取らない：{names}",
    ]
    assert source.calls == 0


async def test_unknown_tool_is_a_protocol_error():
    """SHOT-CAUSE-02：ない道具の名前は、道具の結果でなくプロトコルのエラー。"""
    async with Client(create_mcp_server(FakeSource(png_bytes()))) as client:
        with pytest.raises(Exception, match="Unknown tool: click"):
            await client.call_tool("click", {})
