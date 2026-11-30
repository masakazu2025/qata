"""MCP の口。契約はルートの contracts/qata-server/mcp.md。

道具の登録は server.py、道具は tools/ に組ごとに一つ。
"""

from .server import create_mcp_server

__all__ = ["create_mcp_server"]
