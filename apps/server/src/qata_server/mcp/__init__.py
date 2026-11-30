"""MCP のインターフェース。契約はルートの contracts/qata-server/mcp.md。

ツールの登録は server.py、ツールは tools/ に組ごとに一つ。
"""

from .server import create_mcp_server

__all__ = ["create_mcp_server"]
