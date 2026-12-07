"""POST /call。確かめてディスパッチャーに渡し、結果か problem を返す。

docs/design/call.md。
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ..core.feature import encode_result
from ..core.problem import (
    InvalidRequestError,
    OriginNotAllowedError,
    QataError,
    UnsupportedMediaTypeError,
    to_problem,
)
from ..runtime import log
from ..runtime.dispatcher import Dispatcher, describe

logger = logging.getLogger(__name__)

# 本文の大きさの上限。超えたら invalid_request
MAX_BODY_BYTES = 16 * 1024 * 1024


class Call(BaseModel):
    """呼び出し。契約の Call。ほかの欄は置かない。"""

    model_config = ConfigDict(extra="forbid", strict=True)

    function: str
    arguments: dict[str, Any] = Field(default_factory=dict)


def check_headers(request: Request) -> None:
    """本文を読む前の確かめ（CALL-RULE-01・02）。"""
    if "origin" in request.headers:
        raise OriginNotAllowedError("Origin のヘッダーが付いた呼び出しは受け付けない")
    media_type = (
        request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    )
    if media_type != "application/json":
        raise UnsupportedMediaTypeError("Content-Type は application/json にする")


async def read_body(request: Request) -> bytes:
    """本文を上限まで読む（CALL-RULE-03）。"""
    too_large = InvalidRequestError(f"本文が大きすぎる（上限 {MAX_BODY_BYTES} バイト）")
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > MAX_BODY_BYTES:
        raise too_large
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > MAX_BODY_BYTES:
            raise too_large
        chunks.append(chunk)
    return b"".join(chunks)


def parse_call(body: bytes) -> Call:
    """本文を呼び出しの形に読む（CALL-RULE-04）。"""
    try:
        return Call.model_validate_json(body)
    except ValidationError as e:
        raise InvalidRequestError(
            f"呼び出しの形が誤っている（{describe(e)}）"
        ) from None


def build_router(dispatcher: Dispatcher) -> APIRouter:
    router = APIRouter()

    @router.post("/call")
    async def call(request: Request) -> Response:  # pyright: ignore[reportUnusedFunction]  デコレーターが登録する
        logger.info("request received")
        try:
            check_headers(request)
            parsed = parse_call(await read_body(request))
            result = await run_in_threadpool(
                dispatcher.dispatch, parsed.function, parsed.arguments
            )
            response = JSONResponse({"result": encode_result(result)})
            logger.info("response status=200")
            return response
        except Exception as e:
            problem = to_problem(e)
            with log.context(code=problem.body["code"]):
                if not isinstance(e, QataError):
                    logger.exception("unexpected error")
                elif e.__cause__ is not None:  # 機能が元の例外を包んで断った
                    logger.warning("cause of %s", problem.body["code"], exc_info=e)
                logger.info("response status=%d", problem.status)
            return JSONResponse(
                problem.body,
                status_code=problem.status,
                media_type="application/problem+json",
            )

    return router
