"""エラーの形。RFC 9457 の Problem Details に、qata のエラーコード（code）を足したもの。

契約はルートの contracts/schemas/problem.schema.json。
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum

from fastapi.responses import JSONResponse
from pydantic import BaseModel

MEDIA_TYPE = "application/problem+json"


class Code(StrEnum):
    CLIENT_NOT_ALLOWED = "client_not_allowed"
    NOT_FOUND = "not_found"
    METHOD_NOT_ALLOWED = "method_not_allowed"
    SCREENSHOT_FAILED = "screenshot_failed"
    INTERNAL_ERROR = "internal_error"


@dataclass(frozen=True)
class ErrorKind:
    status: int
    title: str


# code ごとの HTTP のステータスと title。同じ code なら同じ title を返す。
KINDS: dict[Code, ErrorKind] = {
    Code.CLIENT_NOT_ALLOWED: ErrorKind(403, "Client not allowed"),
    Code.NOT_FOUND: ErrorKind(404, "Not found"),
    Code.METHOD_NOT_ALLOWED: ErrorKind(405, "Method not allowed"),
    Code.SCREENSHOT_FAILED: ErrorKind(503, "Screenshot failed"),
    Code.INTERNAL_ERROR: ErrorKind(500, "Internal error"),
}


class Problem(BaseModel):
    type: str = "about:blank"
    title: str
    status: int
    detail: str | None = None
    code: str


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
