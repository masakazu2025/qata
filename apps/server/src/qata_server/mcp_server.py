"""MCP の口と道具。契約はルートの contracts/qata-server/mcp.md。

道具の形（inputSchema と、エラーの書き方）を契約どおりに決めるため、
MCPServer ではなく低い層の Server を使う（docs/adr/0001-mcp-lowlevel-server.md）。
"""

from __future__ import annotations

import base64
import logging
from typing import Any, Protocol

from mcp.server import Server, ServerRequestContext
from mcp.shared.exceptions import MCPError
from mcp.types import (
    INVALID_PARAMS,
    CallToolRequestParams,
    CallToolResult,
    ImageContent,
    ListToolsResult,
    PaginatedRequestParams,
    TextContent,
    Tool,
)

from . import __version__
from .errors import Code, ToolFailure

logger = logging.getLogger(__name__)

TAKE_SCREENSHOT = "take_screenshot"

TAKE_SCREENSHOT_TOOL = Tool(
    name=TAKE_SCREENSHOT,
    description=(
        "テストする端末の、全モニターを一枚に撮ったスクリーンショットを返す。"
        "撮れなかったときは、一行目にエラーの code、二行目から説明を書いた文字を返す。"
    ),
    input_schema={"type": "object", "properties": {}, "additionalProperties": False},
)


class ScreenshotSource(Protocol):
    async def get_screenshot(self) -> bytes: ...


def error_result(code: Code, message: str = "") -> CallToolResult:
    text = f"{code}\n{message}" if message else str(code)
    return CallToolResult(content=[TextContent(type="text", text=text)], is_error=True)


async def take_screenshot(
    source: ScreenshotSource, arguments: dict[str, Any] | None
) -> CallToolResult:
    if arguments:
        return error_result(
            Code.INVALID_ARGUMENTS,
            f"{TAKE_SCREENSHOT} は引数を取らない：{', '.join(sorted(arguments))}",
        )
    try:
        png = await source.get_screenshot()
    except ToolFailure as exc:
        logger.info("%s が撮れなかった：%s", TAKE_SCREENSHOT, exc.code)
        return error_result(exc.code, exc.message)
    except Exception:
        # 中の様子が漏れないよう、説明は付けない。様子はログに出す
        logger.exception("%s で予期しないエラー", TAKE_SCREENSHOT)
        return error_result(Code.INTERNAL_ERROR)
    data = base64.b64encode(png).decode("ascii")
    return CallToolResult(
        content=[ImageContent(type="image", data=data, mime_type="image/png")]
    )


def create_mcp_server(source: ScreenshotSource) -> Server[Any]:
    async def list_tools(
        ctx: ServerRequestContext[Any], params: PaginatedRequestParams | None
    ) -> ListToolsResult:
        return ListToolsResult(tools=[TAKE_SCREENSHOT_TOOL])

    async def call_tool(
        ctx: ServerRequestContext[Any], params: CallToolRequestParams
    ) -> CallToolResult:
        if params.name != TAKE_SCREENSHOT:
            raise MCPError(code=INVALID_PARAMS, message=f"Unknown tool: {params.name}")
        return await take_screenshot(source, params.arguments)

    def input_schema(name: str) -> dict[str, Any] | None:
        return TAKE_SCREENSHOT_TOOL.input_schema if name == TAKE_SCREENSHOT else None

    return Server(
        "qata-server",
        version=__version__,
        on_list_tools=list_tools,
        on_call_tool=call_tool,
        get_tool_input_schema=input_schema,
    )
