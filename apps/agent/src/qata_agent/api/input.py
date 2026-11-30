"""POST /key-press のパス。docs/design/key-press.md（KEY-ROUTE・KEY-BODY）。"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated, Any, cast

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from .. import log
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
    """本文から押すキーの名前を取り出す。上から順に確かめる（KEY-BODY）。

    文には、受けた値（欄の名前・key の値）を入れない（ERR-SECRET-02）。
    """
    try:
        # UTF-8 だけを読む（頭の BOM は外す）。json.loads にバイト列を渡すと、
        # UTF-16・UTF-32 も読んでしまうため（KEY-BODY-01）
        data: object = json.loads(body.decode("utf-8-sig"))
    except (ValueError, RecursionError):  # KEY-BODY-01
        raise InvalidRequestError("要求の本文が JSON として読めない") from None
    if not isinstance(data, dict):  # KEY-BODY-02
        raise InvalidRequestError("要求の本文が JSON のオブジェクトでない")
    fields = cast(dict[str, object], data)
    if fields.keys() - {"key"}:  # KEY-BODY-03
        raise InvalidRequestError(
            "要求の本文に、受け付けない欄がある（受け付けるのは key だけ）"
        )
    if "key" not in fields:  # KEY-BODY-04
        raise InvalidRequestError("要求の本文に key がない")
    key = fields["key"]
    if not isinstance(key, str):  # KEY-BODY-05
        raise InvalidRequestError("key が文字列でない")
    if key not in SCAN_CODES:  # KEY-BODY-06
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
    with log.context(operation="key_press"):  # LOG-CTX-06
        key = key_from_body(await request.body())
        logger.info("キー %s を押す", key)  # LOG-LEVEL-06
        # 押す処理は別のスレッドで回し、上限までだけ待つ（KEY-WAIT）
        await key_press.runner.run(lambda: key_press.press(key))
        logger.info("キー %s を押した", key)
        return JSONResponse({"key": key})
