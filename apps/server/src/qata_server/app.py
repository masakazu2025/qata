"""qata-server の HTTP の口。いまは MCP の口（/mcp）だけを置く。

/mcp の中は MCP の決まりに従う。/mcp のほかの 404・405 は、アプリ共通の code
（contracts/README.md）を Problem Details で返す（docs/design/mcp-endpoint.md）。
"""

from __future__ import annotations

import ipaddress
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse, Response
from starlette.types import ASGIApp, Receive, Scope, Send

from . import __version__
from .agent import AgentClient
from .mcp_server import ScreenshotSource, create_mcp_server

MCP_PATH = "/mcp"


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
            response = JSONResponse(
                {
                    "type": "about:blank",
                    "title": "Client not allowed",
                    "status": 403,
                    "detail": "同じ端末（127.0.0.1）からだけ受ける",
                    "code": "client_not_allowed",
                },
                status_code=403,
                media_type="application/problem+json",
            )
            await response(scope, receive, send)


# アプリ共通の code（contracts/README.md）。同じ code なら同じ title にする
COMMON_PROBLEMS = {
    404: ("not_found", "Not Found"),
    405: ("method_not_allowed", "Method Not Allowed"),
}


def problem_response(
    status: int, code: str, title: str, headers: Mapping[str, str] | None = None
) -> JSONResponse:
    # 呼ばれた道に秘密が入りうるので、detail は付けない
    return JSONResponse(
        {"type": "about:blank", "title": title, "status": status, "code": code},
        status_code=status,
        media_type="application/problem+json",
        headers=headers,
    )


async def common_http_problem(request: Request, exc: Exception) -> Response:
    """FastAPI の 404・405 を、アプリ共通の code の Problem に置き換える。"""
    assert isinstance(exc, HTTPException)
    if exc.status_code not in COMMON_PROBLEMS:
        # ほかの HTTP のエラーは、まだ決めていないので FastAPI の既定のまま
        return await http_exception_handler(request, exc)
    code, title = COMMON_PROBLEMS[exc.status_code]
    return problem_response(exc.status_code, code, title, exc.headers)


def create_app(source: ScreenshotSource | None = None) -> FastAPI:
    server = create_mcp_server(source if source is not None else AgentClient())
    # 道具は一回呼んで一回返すだけなので、セッションを持たず、JSON で返す
    # （docs/adr/0001-mcp-lowlevel-server.md）
    mcp_app = server.streamable_http_app(
        streamable_http_path=MCP_PATH, stateless_http=True, json_response=True
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        async with server.session_manager.run():
            yield

    app = FastAPI(
        title="qata-server",
        version=__version__,
        description="テストケースの検証・登録、実行の指揮、結果の保存。",
        lifespan=lifespan,
        # 説明の画面は置かない。HTTP の口（web とのやり取り）を足すときに決め直す
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        # /mcp/ を /mcp に転送しない。ない道として 404 にする
        redirect_slashes=False,
        exception_handlers={HTTPException: common_http_problem},
    )
    app.router.routes.extend(mcp_app.routes)
    app.add_middleware(LoopbackOnly)
    return app
