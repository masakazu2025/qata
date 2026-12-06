"""MCP のサーバー。ツールを登録するだけ。"""

from __future__ import annotations

from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.types import CallToolResult
from pydantic import Field

from qata_server.agent.client import AgentClient
from qata_server.mcp.tools import call_agent


def build_server(client: AgentClient) -> MCPServer:
    server = MCPServer("qata-server")

    @server.tool(name=call_agent.NAME, description=call_agent.DESCRIPTION)
    async def _call_agent(
        function: str,
        arguments: dict[str, Any] = Field(default_factory=dict),  # noqa: B008  # null を断り、省くと {} にする
    ) -> CallToolResult:
        return await call_agent.run(client, function, arguments)

    return server
