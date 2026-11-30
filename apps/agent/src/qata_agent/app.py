"""qata-agent の HTTP の口。契約はルートの contracts/qata-agent/openapi.yaml。

組み立ては create_app の一か所でする（docs/adr/0010）。
"""

from __future__ import annotations

import ipaddress
import logging
from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import FastAPI, Request, Response
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import __version__, log
from .problem import (
    MEDIA_TYPE,
    AgentError,
    Code,
    Problem,
    code_for_status,
    error_response,
    problem_response,
)
from .runner import CAPTURE_TIMEOUT, CaptureRunner
from .screenshot import capture_png

logger = logging.getLogger(__name__)

Capture = Callable[[], bytes]

SCREENSHOT_RESPONSES: dict[int | str, dict[str, Any]] = {
    200: {
        "description": "撮れた",
        "content": {
            "image/png": {"schema": {"type": "string", "contentMediaType": "image/png"}}
        },
    },
    "default": {
        "description": "撮れなかった",
        "content": {MEDIA_TYPE: {"schema": Problem.model_json_schema()}},
    },
}


def is_loopback(host: str | None) -> bool:
    if host is None:
        return False
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


async def only_loopback(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    # 待ち受けは 127.0.0.1 だけにしているが、念のため相手も確かめる
    host = request.client.host if request.client else None
    if not is_loopback(host):
        return problem_response(
            Code.CLIENT_NOT_ALLOWED, "同じ端末（127.0.0.1）からだけ受ける"
        )
    return await call_next(request)


def operation_of(request: Request) -> str | None:
    """振り分けた先の口の名前（操作の名前）。振り分ける前のエラーでは None。"""
    name = getattr(request.scope.get("route"), "name", None)
    return name if isinstance(name, str) else None


def add_error_handlers(app: FastAPI) -> None:
    """例外を契約の形にする口を足す。

    どの例外をどの code にするかは problem.py が持つ。
    """

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException) -> Response:
        return problem_response(code_for_status(exc.status_code), headers=exc.headers)

    @app.exception_handler(AgentError)
    async def agent_error(request: Request, exc: AgentError) -> Response:
        with log.context(operation=operation_of(request), code=exc.code):  # LOG-CTX-03
            logger.warning("%s", exc)
        return error_response(exc)

    @app.exception_handler(Exception)
    async def internal_error(request: Request, exc: Exception) -> Response:
        # スタックトレースは、このあと uvicorn がログに出す（一回だけ）
        return problem_response(Code.INTERNAL_ERROR)


def add_screenshot_route(app: FastAPI, runner: CaptureRunner) -> None:
    @app.get(
        "/screenshot",
        name="screenshot",
        operation_id="getScreenshot",
        summary="スクリーンショットを撮って返す",
        description=(
            "その端末の全モニターを一枚に撮ったスクリーンショットを、PNG で返す。"
        ),
        response_class=Response,
        responses=SCREENSHOT_RESPONSES,
    )
    async def get_screenshot() -> Response:
        with log.context(operation="screenshot"):  # LOG-CTX-01
            # 撮る処理は別のスレッドで回し、上限までだけ待つ（SHOT-WAIT）
            return Response(await runner.run(), media_type="image/png")


def create_app(
    capture: Capture = capture_png, capture_timeout: float = CAPTURE_TIMEOUT
) -> FastAPI:
    runner = CaptureRunner(capture, capture_timeout)
    app = FastAPI(
        title="qata-agent",
        version=__version__,
        description="Windows 上で操作を実行し、結果とスクリーンショットを返す。",
        # /screenshot/ などを 307 で送り直さず、404 にする（SHOT-ROUTE-06）
        redirect_slashes=False,
    )
    app.state.runner = runner
    app.middleware("http")(only_loopback)
    add_error_handlers(app)
    add_screenshot_route(app, runner)
    return app
