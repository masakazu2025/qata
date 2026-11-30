"""GET /screenshot のパス。docs/design/screenshot.md。"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request, Response

from .. import log
from ..problem import MEDIA_TYPE, Problem
from ..runner import TimedRunner

router = APIRouter()

RESPONSES: dict[int | str, dict[str, Any]] = {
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


@dataclass(frozen=True)
class Screenshot:
    """このパスが使うもの。create_app が組み立てて app.state.screenshot に置く。"""

    capture: Callable[[], bytes]
    runner: TimedRunner


def parts(request: Request) -> Screenshot:
    screenshot: Screenshot = request.app.state.screenshot
    return screenshot


@router.get(
    "/screenshot",
    name="screenshot",
    operation_id="getScreenshot",
    summary="スクリーンショットを撮って返す",
    description="その端末の全モニターを一枚に撮ったスクリーンショットを、PNG で返す。",
    response_class=Response,
    responses=RESPONSES,
)
async def get_screenshot(screenshot: Annotated[Screenshot, Depends(parts)]) -> Response:
    with log.context(operation="screenshot"):  # LOG-CTX-01
        # 撮る処理は別のスレッドで回し、上限までだけ待つ（SHOT-WAIT）
        png = await screenshot.runner.run(screenshot.capture)
        return Response(png, media_type="image/png")
