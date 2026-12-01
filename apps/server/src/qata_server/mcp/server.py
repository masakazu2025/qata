"""MCP のインターフェース：ツールの一覧と呼び出し。

契約はルートの contracts/qata-server/mcp.md。
ツールの形（inputSchema と、エラーの書き方）を契約どおりに決めるため、
MCPServer ではなく低い層の Server を使う（docs/adr/0001-mcp-lowlevel-server.md）。
ツールは tools/ の登録の表から引く（docs/adr/0013-tool-registry.md）。
ツールの中の例外は、ここで errors.py の表で code と説明にし、ツールの結果にする。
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
from .tools import load_tools

logger = logging.getLogger(__name__)


def error_result(exc: Exception) -> CallToolResult:
    """例外を、errors.py の表で code と説明にし、ツールのエラーの結果にする。"""
    code, message = to_code(exc)
    with log.add_context(code=code):
        if isinstance(exc, QataError):
            logger.info("ツールがエラーを返した")
        else:
            # 例外のスタックは、口で一回だけ出す。結果には中の様子を出さない
            logger.error("ツールで予期しないエラー", exc_info=exc)
    text = f"{code}\n{message}" if message else str(code)
    return CallToolResult(content=[TextContent(type="text", text=text)], is_error=True)


def create_mcp_server(backend: Any) -> Server[Any]:
    """backend はツールが使う中身（app.py の Backend。docs/adr/0015）。"""
    table = load_tools()

    async def list_tools(
        ctx: ServerRequestContext[Any], params: PaginatedRequestParams | None
    ) -> ListToolsResult:
        return ListToolsResult(tools=[entry.describe() for entry in table.values()])

    async def call_tool(
        ctx: ServerRequestContext[Any], params: CallToolRequestParams
    ) -> CallToolResult:
        entry = table.get(params.name)
        if entry is None:
            # 名前は呼ぶ側の値なので、ログの文脈に入れない
            raise MCPError(code=INVALID_PARAMS, message=f"Unknown tool: {params.name}")
        with log.add_context(operation=params.name):
            logger.info("ツールが呼ばれた")
            try:
                result = await entry.call(backend, params.arguments)
            except Exception as exc:  # 口なので、どの例外もツールの結果に変える
                return error_result(exc)
            logger.info("ツールが結果を返した")
            return result

    def input_schema(name: str) -> dict[str, Any] | None:
        entry = table.get(name)
        return entry.describe().input_schema if entry is not None else None

    return Server(
        "qata-server",
        version=__version__,
        on_list_tools=list_tools,
        on_call_tool=call_tool,
        get_tool_input_schema=input_schema,
    )
