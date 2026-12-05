"""POST /key-press のパス。仕様書は docs/spec/agent/functions/press-key.md。"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from .. import log
from ..body import json_object
from ..problem import MEDIA_TYPE, InvalidRequestError, Problem
from ..runner import TimedRunner
from ..windows.keys import SCAN_CODES

logger = logging.getLogger(__name__)

router = APIRouter()

_KEY_SCHEMA: dict[str, Any] = {"type": "string", "enum": list(SCAN_CODES)}
_BODY_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["key"],
    "additionalProperties": False,
    "properties": {"key": _KEY_SCHEMA},
}
_PROBLEM = {MEDIA_TYPE: {"schema": Problem.model_json_schema()}}
RESPONSES: dict[int | str, dict[str, Any]] = {
    200: {
        "description": "押した",
        "content": {"application/json": {"schema": _BODY_SCHEMA}},
    },
    400: {"description": "本文が契約と違う（invalid_request）", "content": _PROBLEM},
    503: {"description": "押せなかった（input_failed）", "content": _PROBLEM},
    "default": {"description": "そのほかのエラー", "content": _PROBLEM},
}


@dataclass(frozen=True)
class KeyPress:
    """このパスが使うもの。create_app が組み立てて app.state.key_press に置く。"""

    press: Callable[[str], None]
    runner: TimedRunner


def parts(request: Request) -> KeyPress:
    key_press: KeyPress = request.app.state.key_press
    return key_press


def key_from_body(body: bytes) -> str:
    """本文から押すキーの名前を取り出す。上から順に確かめる。

    文には、受けた値（欄の名前・key の値）を入れない。
    """
    fields = json_object(body)
    if fields.keys() - {"key"}:
        raise InvalidRequestError(
            "要求の本文に、受け付けない欄がある（受け付けるのは key だけ）"
        )
    if "key" not in fields:
        raise InvalidRequestError("要求の本文に key がない")
    key = fields["key"]
    if not isinstance(key, str):
        raise InvalidRequestError("key が文字列でない")
    if key not in SCAN_CODES:
        raise InvalidRequestError(
            "key が、受け付けるキーの名前の一覧"
            "（contracts/schemas/key-name.schema.json）にない"
        )
    return key


@router.post(
    "/key-press",
    name="key_press",
    operation_id="pressKey",
    summary="キーを一つ押す",
    description=(
        "名前で指したキーを一つ押して、すぐ離す。"
        "キーは、そのときキーボードのフォーカスがあるところに届く。"
        "画面がロックされているときなど、押した入力が狙ったウィンドウに届かないときは、"
        "押さずにエラーにする。"
    ),
    response_class=JSONResponse,
    responses=RESPONSES,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {"application/json": {"schema": _BODY_SCHEMA}},
        }
    },
)
async def press_key(
    request: Request, key_press: Annotated[KeyPress, Depends(parts)]
) -> JSONResponse:
    with log.context(operation="key_press"):
        key = key_from_body(await request.body())
        logger.info("キー %s を押す", key)
        # 押す処理は別のスレッドで回し、上限までだけ待つ（KEY-WAIT）
        await key_press.runner.run(lambda: key_press.press(key))
        logger.info("キー %s を押した", key)
        return JSONResponse({"key": key})
