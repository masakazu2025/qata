"""qata-agent の HTTP の口。契約はルートの contracts/qata-agent/openapi.yaml。"""

from __future__ import annotations

import ipaddress
import logging
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import __version__
from .problem import MEDIA_TYPE, Code, Problem, problem_response
from .runner import CAPTURE_TIMEOUT, CaptureRunner
from .screenshot import ScreenshotError, capture_png

logger = logging.getLogger(__name__)

Capture = Callable[[], bytes]

_STATUS_CODES = {404: Code.NOT_FOUND, 405: Code.METHOD_NOT_ALLOWED}


def is_loopback(host: str | None) -> bool:
    if host is None:
        return False
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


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

    @app.middleware("http")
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

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException) -> Response:
        code = _STATUS_CODES.get(exc.status_code, Code.INTERNAL_ERROR)
        return problem_response(code, headers=exc.headers)

    @app.exception_handler(ScreenshotError)
    async def screenshot_error(request: Request, exc: ScreenshotError) -> Response:
        logger.warning("%s", exc)
        return problem_response(Code.SCREENSHOT_FAILED, str(exc))

    @app.exception_handler(Exception)
    async def internal_error(request: Request, exc: Exception) -> Response:
        # スタックトレースは、このあと uvicorn がログに出す
        return problem_response(Code.INTERNAL_ERROR)

    @app.get(
        "/screenshot",
        operation_id="getScreenshot",
        summary="スクリーンショットを撮って返す",
        description=(
            "その端末の全モニターを一枚に撮ったスクリーンショットを、PNG で返す。"
        ),
        response_class=Response,
        responses={
            200: {
                "description": "撮れた",
                "content": {
                    "image/png": {
                        "schema": {"type": "string", "contentMediaType": "image/png"}
                    }
                },
            },
            "default": {
                "description": "撮れなかった",
                "content": {MEDIA_TYPE: {"schema": Problem.model_json_schema()}},
            },
        },
    )
    async def get_screenshot() -> Response:
        # 撮る処理は別のスレッドで回し、上限までだけ待つ（SHOT-WAIT）
        return Response(await runner.run(), media_type="image/png")

    return app
