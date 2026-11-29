"""同じ端末からだけ受ける（docs/adr/0004-loopback-only.md、docs/design/mcp-endpoint.md）。"""

from __future__ import annotations

import ipaddress

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from .errors import CLIENT_NOT_ALLOWED


def is_loopback(host: str | None) -> bool:
    if host is None:
        return False
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


class LoopbackOnly:
    """相手が同じ端末でなければ 403 で断る（docs/adr/0004-loopback-only.md）。

    MCP の口は応答を流して返すことがあるので、BaseHTTPMiddleware を使わず ASGI で書く。
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        kind = scope["type"]
        client = scope.get("client")
        if kind not in ("http", "websocket") or is_loopback(
            client[0] if client else None
        ):
            await self.app(scope, receive, send)
        elif kind == "websocket":
            # 受け入れる前に閉じる。uvicorn は 403 で断る
            await send({"type": "websocket.close", "code": 1008})
        else:
            status, code, title = CLIENT_NOT_ALLOWED
            response = JSONResponse(
                {
                    "type": "about:blank",
                    "title": title,
                    "status": int(status),
                    "detail": "同じ端末（127.0.0.1）からだけ受ける",
                    "code": str(code),
                },
                status_code=status,
                media_type="application/problem+json",
            )
            await response(scope, receive, send)
