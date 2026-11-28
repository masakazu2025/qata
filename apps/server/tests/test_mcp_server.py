"""道具 take_screenshot。MCP のクライアントから、同じプロセスの中で呼ぶ。"""

from __future__ import annotations

import base64

import pytest
from mcp import Client
from mcp.types import CallToolResult, ImageContent, TextContent

from qata_server.errors import Code, ToolFailure
from qata_server.mcp_server import create_mcp_server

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
    async with Client(create_mcp_server(FakeSource(png_bytes()))) as client:
        tools = (await client.list_tools()).tools
    assert [tool.name for tool in tools] == ["take_screenshot"]
    assert tools[0].description
    assert tools[0].input_schema == {
        "type": "object",
        "properties": {},
        "additionalProperties": False,
    }


async def test_returns_one_png_image():
    result = await call(FakeSource(png_bytes()))
    assert result.is_error is False
    assert len(result.content) == 1
    image = result.content[0]
    assert isinstance(image, ImageContent)
    assert image.mime_type == "image/png"
    assert base64.b64decode(image.data) == png_bytes()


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
    result = await call(FakeSource(ToolFailure(code, "説明の一行目\n説明の二行目")))
    assert error_lines(result) == [str(code), "説明の一行目", "説明の二行目"]


async def test_unexpected_error_is_internal_error_without_detail():
    result = await call(FakeSource(RuntimeError("中の様子 C:\\secret")))
    assert error_lines(result) == ["internal_error"]


async def test_arguments_are_rejected_without_calling_agent():
    source = FakeSource(png_bytes())
    result = await call(source, {"monitor": 1})
    lines = error_lines(result)
    assert lines[0] == "invalid_arguments"
    assert "monitor" in lines[1]
    assert source.calls == 0


async def test_unknown_tool_is_a_protocol_error():
    async with Client(create_mcp_server(FakeSource(png_bytes()))) as client:
        with pytest.raises(Exception, match="Unknown tool"):
            await client.call_tool("click", {})
