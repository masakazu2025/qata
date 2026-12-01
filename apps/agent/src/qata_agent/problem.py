"""エラーの形と、例外を契約のコードに変える表（qata-agent でこの一か所だけ）。

形は RFC 9457 の Problem Details に、qata のエラーコード（code）を足したもの。
契約はルートの contracts/schemas/problem.schema.json。決めた理由は docs/adr/0009。
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import ClassVar

from fastapi.responses import JSONResponse
from pydantic import BaseModel

MEDIA_TYPE = "application/problem+json"


class Code(StrEnum):
    INVALID_REQUEST = "invalid_request"
    POSITION_OUT_OF_SCREEN = "position_out_of_screen"
    CLIENT_NOT_ALLOWED = "client_not_allowed"
    NOT_FOUND = "not_found"
    METHOD_NOT_ALLOWED = "method_not_allowed"
    SCREENSHOT_FAILED = "screenshot_failed"
    INPUT_FAILED = "input_failed"
    INTERNAL_ERROR = "internal_error"


class AgentError(Exception):
    """中身が投げる例外の基底。契約のコードを code に持つ。HTTP の形は知らない。

    文（str(exc)）は detail になる（internal_error のときは付けない）。
    受けた要求の中身を入れない（ERR-SECRET-02）。
    """

    code: ClassVar[Code] = Code.INTERNAL_ERROR


class InvalidRequestError(AgentError):
    """要求の本文が契約と違う。文には、受けた値を入れない（ERR-SECRET-02）。"""

    code = Code.INVALID_REQUEST


@dataclass(frozen=True)
class ErrorKind:
    status: int
    title: str


# code ごとの HTTP のステータスと title。同じ code なら同じ title を返す。
# 違う code が同じステータスのこともある（ERR-FORM-03）
KINDS: dict[Code, ErrorKind] = {
    Code.INVALID_REQUEST: ErrorKind(400, "Invalid request"),
    Code.POSITION_OUT_OF_SCREEN: ErrorKind(400, "Position out of screen"),
    Code.CLIENT_NOT_ALLOWED: ErrorKind(403, "Client not allowed"),
    Code.NOT_FOUND: ErrorKind(404, "Not found"),
    Code.METHOD_NOT_ALLOWED: ErrorKind(405, "Method not allowed"),
    Code.SCREENSHOT_FAILED: ErrorKind(503, "Screenshot failed"),
    Code.INPUT_FAILED: ErrorKind(503, "Input failed"),
    Code.INTERNAL_ERROR: ErrorKind(500, "Internal error"),
}

# フレームワークが出す HTTP のエラーの、ステータスごとの code。
# ほかは internal_error（ERR-CAUSE-13）
_STATUS_CODES: dict[int, Code] = {404: Code.NOT_FOUND, 405: Code.METHOD_NOT_ALLOWED}


class Problem(BaseModel):
    type: str = "about:blank"
    title: str
    status: int
    detail: str | None = None
    code: str


def code_for_status(status: int) -> Code:
    """フレームワークが出した HTTP のエラーのステータスを、契約の code にする。"""
    return _STATUS_CODES.get(status, Code.INTERNAL_ERROR)


def problem_response(
    code: Code, detail: str | None = None, headers: Mapping[str, str] | None = None
) -> JSONResponse:
    kind = KINDS[code]
    body = Problem(title=kind.title, status=kind.status, detail=detail, code=code)
    return JSONResponse(
        body.model_dump(exclude_none=True),
        status_code=kind.status,
        media_type=MEDIA_TYPE,
        headers=headers,
    )


def error_response(error: AgentError) -> JSONResponse:
    """中身が投げた例外を、その code の形にする。文を detail にする。

    code を決めていない例外（internal_error）は、中の様子を出さないよう
    detail を付けない（ERR-CAUSE-12・ERR-FORM-04）。
    """
    if error.code is Code.INTERNAL_ERROR:
        return problem_response(Code.INTERNAL_ERROR)
    return problem_response(error.code, str(error))
