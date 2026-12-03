"""qata-server の組み立て。MCP（/mcp）・REST（/api/）・画面のファイル（/）を差し込む。

/mcp の中は MCP の決まりに従う。/mcp のほかの 404・405 は、アプリ共通の code
（contracts/README.md）を Problem Details で返す（docs/design/mcp-endpoint.md）。
"""

from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Protocol

from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler
from sqlalchemy import Engine
from starlette.exceptions import HTTPException
from starlette.responses import Response

from . import __version__
from .agent import AgentClient
from .browser_guard import BrowserGuard
from .db import open_database
from .errors import ROUTING_PROBLEMS
from .loopback import LoopbackOnly
from .mcp import create_mcp_server
from .mcp.cancel import StopRunOnCancel
from .mcp.tools.operations import KeyPresser, ScreenTapper
from .mcp.tools.screenshot import ScreenshotSource
from .operations.key_names import key_names
from .problem import problem_response
from .procedures.service import ProcedureService
from .procedures.store import SqlProcedureStore
from .rest import procedure_writes as rest_writes
from .rest import procedures as rest_procedures
from .rest.methods import MethodNotAllowedRoute
from .translation.service import PositionTableService
from .translation.store import SqlPositionTableStore
from .web_files import WebFilesRoute, warn_if_not_built

MCP_PATH = "/mcp"


class Agent(ScreenshotSource, KeyPresser, ScreenTapper, Protocol):
    """ツールが使う中身。ツールごとの Protocol を合わせたもの（docs/adr/0013）。"""


class Backend:
    """ツールに渡す中身。qata-agent を呼ぶ部品、手順と位置の表を持つ部品をまとめる。

    ツールは、自分の Protocol で要るものだけを使う（docs/adr/0013・0015）。
    """

    def __init__(
        self,
        agent: Agent,
        procedures: ProcedureService,
        position_tables: PositionTableService,
    ) -> None:
        self._agent = agent
        self.procedures = procedures
        self.position_tables = position_tables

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


async def common_http_problem(request: Request, exc: Exception) -> Response:
    """FastAPI の 404・405 を、アプリ共通の code の Problem に置き換える。"""
    if not isinstance(exc, HTTPException):
        # HTTPException だけに付ける処理なので、ほかは来ない
        raise TypeError(type(exc).__name__)
    if exc.status_code not in ROUTING_PROBLEMS:
        # ほかの HTTP のエラーは、まだ決めていないので FastAPI の既定のまま
        return await http_exception_handler(request, exc)
    code, title = ROUTING_PROBLEMS[exc.status_code]
    # 呼ばれたパスに秘密が入りうるので、detail は付けない
    return problem_response(exc.status_code, code, title, headers=exc.headers)


def _add_web_interfaces(
    app: FastAPI, procedures: ProcedureService, web_dir: Path | None
) -> None:
    """qata-web 向けの REST と画面のファイルを足す。"""
    # REST は、MCP と同じ procedures を呼ぶ（再生中も一つ。docs/adr/0020）
    app.state.procedures = procedures
    routers = (rest_procedures.router, rest_writes.router)
    # 受け付けないメソッドは、REST のルートより先に見る
    app.router.routes.append(MethodNotAllowedRoute(*routers))
    for router in routers:
        app.include_router(router)
    if web_dir is not None:
        warn_if_not_built(web_dir)
        # 画面のファイルは最後に置き、ほかのパスを先に当てる
        app.router.routes.append(WebFilesRoute(web_dir))


def _position_tables(engine: Engine) -> PositionTableService:
    return PositionTableService(SqlPositionTableStore(engine), key_names)


def create_app(
    agent: Agent | None = None,
    engine: Engine | None = None,
    web_dir: Path | None = None,
) -> FastAPI:
    """agent は qata-agent を呼ぶ部品、engine は保存先（なければメモリ）。

    web_dir は画面のファイルの場所（なければ配らない）。
    """
    agent = agent if agent is not None else AgentClient()
    engine = engine if engine is not None else open_database(None)
    procedures = ProcedureService(
        SqlProcedureStore(engine),
        agent,
        key_names,
    )
    server = create_mcp_server(Backend(agent, procedures, _position_tables(engine)))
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
        # 説明の画面と openapi.json は置かない（REST の形は契約を正にする）
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        # /mcp/ を /mcp に転送しない。ない道として 404 にする
        redirect_slashes=False,
        exception_handlers={HTTPException: common_http_problem},
    )
    app.router.routes.extend(mcp_app.routes)
    _add_web_interfaces(app, procedures, web_dir)
    # 後に足したものほど外側。接続元 → ブラウザの確かめ → MCP の取り消し → パス
    app.add_middleware(StopRunOnCancel, path=MCP_PATH)
    app.add_middleware(BrowserGuard, mcp_path=MCP_PATH)
    app.add_middleware(LoopbackOnly)
    return app
