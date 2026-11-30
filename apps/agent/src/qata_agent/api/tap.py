"""POST /tap のパス。docs/design/tap.md（TAP-ROUTE・TAP-BODY）。"""

from __future__ import annotations

import logging
import math
from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from .. import log
from ..body import json_object
from ..problem import MEDIA_TYPE, InvalidRequestError, Problem
from ..runner import TimedRunner

logger = logging.getLogger(__name__)

router = APIRouter()

# 契約の contracts/schemas/screen-position.schema.json と同じ形（テストで突き合わせる）
POSITION_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "x": {"type": "integer", "minimum": 0},
        "y": {"type": "integer", "minimum": 0},
    },
    "required": ["x", "y"],
    "additionalProperties": False,
}
_PROBLEM = {MEDIA_TYPE: {"schema": Problem.model_json_schema()}}
RESPONSES: dict[int | str, dict[str, Any]] = {
    200: {
        "description": "タップした",
        "content": {"application/json": {"schema": POSITION_SCHEMA}},
    },
    400: {
        "description": "本文が契約と違う（invalid_request）、位置が画面の外"
        "（position_out_of_screen）",
        "content": _PROBLEM,
    },
    503: {"description": "タップできなかった（input_failed）", "content": _PROBLEM},
    "default": {"description": "そのほかのエラー", "content": _PROBLEM},
}


@dataclass(frozen=True)
class Tap:
    """このパスが使うもの。create_app が組み立てて app.state.tap に置く。"""

    tap: Callable[[int, int], None]
    runner: TimedRunner


def parts(request: Request) -> Tap:
    tap: Tap = request.app.state.tap
    return tap


def coordinate(fields: dict[str, object], name: str) -> int:
    """x か y を、0 以上の整数として取り出す（TAP-BODY-04〜10）。"""
    if name not in fields:  # TAP-BODY-04・05
        raise InvalidRequestError(f"要求の本文に {name} がない")
    value = fields[name]
    # bool は int の子だが、JSON の true・false なので整数にしない（TAP-BODY-06・08）
    if isinstance(value, float) and math.isfinite(value) and value.is_integer():
        value = int(value)  # TAP-BODY-10
    if isinstance(value, bool) or not isinstance(value, int):  # TAP-BODY-06・08
        raise InvalidRequestError(f"{name} が整数でない")
    if value < 0:  # TAP-BODY-07・09
        raise InvalidRequestError(f"{name} が負の数")
    return value


def position_from_body(body: bytes) -> tuple[int, int]:
    """本文からタップする位置を取り出す。上から順に確かめる（TAP-BODY）。

    文には、受けた値（欄の名前・x と y の値）を入れない（ERR-SECRET-02）。
    """
    fields = json_object(body)  # TAP-BODY-01・02
    if fields.keys() - {"x", "y"}:  # TAP-BODY-03
        raise InvalidRequestError(
            "要求の本文に、受け付けない欄がある（受け付けるのは x と y だけ）"
        )
    # x を先に確かめる。x と y の誤りが重なったら、x の誤りを返す
    return coordinate(fields, "x"), coordinate(fields, "y")


@router.post(
    "/tap",
    name="tap",
    operation_id="tap",
    summary="画面の位置を一つタップする",
    description=(
        "座標で指した画面の位置を一つタップする（触れて、すぐ離す）。"
        "Windows のタッチの入力として送る。座標は GET /screenshot の画像の画素の位置。"
        "画面がロックされているときなど、入力が狙ったウィンドウに届かないときと、"
        "位置が画面の外のときは、タップせずにエラーにする。"
    ),
    response_class=JSONResponse,
    responses=RESPONSES,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {"application/json": {"schema": POSITION_SCHEMA}},
        }
    },
)
async def tap(
    request: Request, tapping: Annotated[Tap, Depends(parts)]
) -> JSONResponse:
    with log.context(operation="tap"):  # LOG-CTX-07
        x, y = position_from_body(await request.body())
        logger.info("位置 (%d, %d) をタップする", x, y)  # LOG-LEVEL-09
        # タップする処理は別のスレッドで回し、上限までだけ待つ（TAP-WAIT）
        await tapping.runner.run(lambda: tapping.tap(x, y))
        logger.info("位置 (%d, %d) をタップした", x, y)
        return JSONResponse({"x": x, "y": y})
