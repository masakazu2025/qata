"""qata-server の HTTP の口。いまは MCP の口（/mcp）だけを置く。

/mcp の中は MCP の決まりに従う。/mcp のほかの 404・405 は、アプリ共通の code
（contracts/README.md）を Problem Details で返す（docs/design/mcp-endpoint.md）。
"""

from __future__ import annotations

from collections.abc import AsyncGenerator, Mapping
from contextlib import asynccontextmanager
from typing import Protocol

from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler
from sqlalchemy import Engine
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse, Response

from . import __version__
from .agent import AgentClient
from .db import open_database
from .errors import ROUTING_PROBLEMS
from .loopback import LoopbackOnly
from .mcp import create_mcp_server
from .mcp.cancel import StopRunOnCancel
from .mcp.tools.operations import KeyPresser, ScreenTapper
from .mcp.tools.screenshot import ScreenshotSource
from .operations.key_names import key_names
from .procedures.service import ProcedureService
from .procedures.store import SqlProcedureStore

MCP_PATH = "/mcp"


class Agent(ScreenshotSource, KeyPresser, ScreenTapper, Protocol):
    """ツールが使う中身。ツールごとの Protocol を合わせたもの（docs/adr/0013）。"""


class Backend:
    """ツールに渡す中身。qata-agent を呼ぶ部品と、手順を持つ部品を一つにまとめる。

    ツールは、自分の Protocol で要るものだけを使う（docs/adr/0013・0015）。
    """

    def __init__(self, agent: Agent, procedures: ProcedureService) -> None:
        self._agent = agent
        self.procedures = procedures

    # 三つの関数は、ツールが引数を確かめたあとに呼ぶ。再生中なら、qata-agent を呼ばずに
    # procedure_running で断る（docs/design/playback.md の PLAY-STATE-05、ADR 0016）
    async def get_screenshot(self) -> bytes:
        self.procedures.playback.ensure_idle()
        return await self._agent.get_screenshot()

    async def press_key(self, key: str) -> None:
        self.procedures.playback.ensure_idle()
        await self._agent.press_key(key)

    async def tap(self, x: int, y: int) -> None:
        self.procedures.playback.ensure_idle()
        await self._agent.tap(x, y)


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
    if not isinstance(exc, HTTPException):
        # HTTPException だけに付ける処理なので、ほかは来ない
        raise TypeError(type(exc).__name__)
    if exc.status_code not in ROUTING_PROBLEMS:
        # ほかの HTTP のエラーは、まだ決めていないので FastAPI の既定のまま
        return await http_exception_handler(request, exc)
    code, title = ROUTING_PROBLEMS[exc.status_code]
    return problem_response(exc.status_code, code, title, exc.headers)


def create_app(agent: Agent | None = None, engine: Engine | None = None) -> FastAPI:
    """agent は qata-agent を呼ぶ部品、engine は手順の保存先（なければメモリ）。"""
    agent = agent if agent is not None else AgentClient()
    engine = engine if engine is not None else open_database(None)
    procedures = ProcedureService(
        SqlProcedureStore(engine),
        agent,
        key_names,
    )
    server = create_mcp_server(Backend(agent, procedures))
    # 道具は一回呼んで一回返すだけなので、セッションを持たず、JSON で返す
    # （docs/adr/0001-mcp-lowlevel-server.md）
    mcp_app = server.streamable_http_app(
        streamable_http_path=MCP_PATH, stateless_http=True, json_response=True
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        async with server.session_manager.run():
            yield
        engine.dispose()  # 止めるとき、保存先の接続を閉じる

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
    app.add_middleware(StopRunOnCancel, path=MCP_PATH)
    app.add_middleware(LoopbackOnly)
    return app
