"""qata-agent の HTTP の口。契約はルートの contracts/qata-agent/openapi.yaml。

組み立ては create_app の一か所でする（docs/adr/0010）。
"""

from __future__ import annotations

import ipaddress
import logging
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import __version__, api, log
from .api.input import KeyPress
from .api.screenshot import Screenshot
from .api.tap import Tap
from .problem import AgentError, Code, code_for_status, error_response, problem_response
from .runner import TimedRunner
from .windows import input as win_input
from .windows import screenshot as win_screenshot
from .windows import touch as win_touch

logger = logging.getLogger(__name__)

Capture = Callable[[], bytes]
Press = Callable[[str], None]
TapAt = Callable[[int, int], None]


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


def create_app(
    capture: Capture = win_screenshot.capture_png,
    capture_timeout: float = win_screenshot.CAPTURE_TIMEOUT,
    press: Press = win_input.press_key,
    tap: TapAt = win_touch.tap,
    input_timeout: float = win_input.PRESS_TIMEOUT,
) -> FastAPI:
    """組み立てる。input_timeout は、キーを押す処理とタップする処理の上限の秒数。

    二つで同じ値を使う（TAP-RANGE-02）。
    """
    app = FastAPI(
        title="qata-agent",
        version=__version__,
        description="Windows 上で操作を実行し、結果とスクリーンショットを返す。",
        # /screenshot/ などを 307 で送り直さず、404 にする（SHOT-ROUTE-06）
        redirect_slashes=False,
    )
    # パスが使うものは、ここで組み立てて app.state に置く（docs/adr/0010）
    # 上限を過ぎた処理の数は、操作ごとに数える（KEY-WAIT-04・TAP-WAIT-04）
    app.state.screenshot = Screenshot(
        capture, TimedRunner(win_screenshot.WORDING, capture_timeout)
    )
    app.state.key_press = KeyPress(press, TimedRunner(win_input.WORDING, input_timeout))
    app.state.tap = Tap(tap, TimedRunner(win_touch.WORDING, input_timeout))
    app.middleware("http")(only_loopback)
    add_error_handlers(app)
    for router in api.routers():  # 登録の表（docs/adr/0012）
        app.include_router(router)
    return app
