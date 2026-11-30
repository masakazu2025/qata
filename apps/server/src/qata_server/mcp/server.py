"""MCP の口：道具の一覧と呼び出し。契約はルートの contracts/qata-server/mcp.md。

道具の形（inputSchema と、エラーの書き方）を契約どおりに決めるため、
MCPServer ではなく低い層の Server を使う（docs/adr/0001-mcp-lowlevel-server.md）。
道具の中の例外は、ここで errors.py の表で code と説明にし、道具の結果にする。
"""

from __future__ import annotations

import logging
from typing import Any

from mcp.server import Server, ServerRequestContext
from mcp.shared.exceptions import MCPError
from mcp.types import (
    INVALID_PARAMS,
    CallToolRequestParams,
    CallToolResult,
    ListToolsResult,
    PaginatedRequestParams,
    TextContent,
)

from .. import __version__, log
from ..errors import QataError, to_code
from .tools.screenshot import (
    TAKE_SCREENSHOT,
    TAKE_SCREENSHOT_TOOL,
    ScreenshotSource,
    take_screenshot,
)

logger = logging.getLogger(__name__)


def error_result(exc: Exception) -> CallToolResult:
    """例外を、errors.py の表で code と説明にし、道具のエラーの結果にする。"""
    code, message = to_code(exc)
    with log.add_context(code=code):
        if isinstance(exc, QataError):
            logger.info("ツールがエラーを返した")
        else:
            # 例外のスタックは、口で一回だけ出す。結果には中の様子を出さない
            logger.error("ツールで予期しないエラー", exc_info=exc)
    text = f"{code}\n{message}" if message else str(code)
    return CallToolResult(content=[TextContent(type="text", text=text)], is_error=True)


def create_mcp_server(source: ScreenshotSource) -> Server[Any]:
    async def list_tools(
        ctx: ServerRequestContext[Any], params: PaginatedRequestParams | None
    ) -> ListToolsResult:
        return ListToolsResult(tools=[TAKE_SCREENSHOT_TOOL])

    async def call_tool(
        ctx: ServerRequestContext[Any], params: CallToolRequestParams
    ) -> CallToolResult:
        if params.name != TAKE_SCREENSHOT:
            # 名前は呼ぶ側の値なので、ログの文脈に入れない
            raise MCPError(code=INVALID_PARAMS, message=f"Unknown tool: {params.name}")
        with log.add_context(operation=params.name):
            logger.info("ツールが呼ばれた")
            try:
                result = await take_screenshot(source, params.arguments)
            except Exception as exc:  # 口なので、どの例外も道具の結果に変える
                return error_result(exc)
            logger.info("ツールが結果を返した")
            return result

    def input_schema(name: str) -> dict[str, Any] | None:
        return TAKE_SCREENSHOT_TOOL.input_schema if name == TAKE_SCREENSHOT else None

    return Server(
        "qata-server",
        version=__version__,
        on_list_tools=list_tools,
        on_call_tool=call_tool,
        get_tool_input_schema=input_schema,
    )
