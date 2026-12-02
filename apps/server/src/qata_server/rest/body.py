"""POST の本文の受け取り方（docs/design/rest-api.md の REST-TYPE・REST-BODY）。"""

from __future__ import annotations

import json

from starlette.datastructures import Headers

from ..errors import Code, QataError

JSON_TYPE = "application/json"


def ensure_json_content_type(headers: Headers) -> None:
    """Content-Type のメディアタイプが application/json でなければ投げる。

    ブラウザが事前の確かめ（プリフライト）なしで送れる呼び出しを断るため。
    """
    values = headers.getlist("content-type")
    if len(values) == 1 and values[0].split(";")[0].strip().lower() == JSON_TYPE:
        return
    raise QataError(Code.UNSUPPORTED_MEDIA_TYPE, f"Content-Type は {JSON_TYPE} にする")


def read_json(body: bytes) -> object:
    """JSON として読む。読めなければ invalid_arguments。本文は説明に載せない。"""
    try:
        return json.loads(body)
    except (ValueError, RecursionError) as exc:
        raise QataError(Code.INVALID_ARGUMENTS, "本文を JSON として読めない") from exc
