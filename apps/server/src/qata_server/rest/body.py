"""本文の受け取り方。

図や表は docs/design/rest-api.md の REST-TYPE・REST-BODY と、
rest-write.md の REST-JSON。
"""

from __future__ import annotations

import json

from starlette.datastructures import Headers

from ..errors import Code, QataError

JSON_TYPE = "application/json"
NOT_JSON = "本文を JSON として読めない"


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
        raise QataError(Code.INVALID_ARGUMENTS, NOT_JSON) from exc


def read_document(body: bytes) -> object:
    """保存する本文を JSON として読む（read_json に、文字の確かめを足したもの）。

    組になっていないサロゲートのある文字は、保存すると応答を作れないので断る
    （REST-JSON-02）。MCP のインターフェースも、JSON として読めないと断る。
    """
    value = read_json(body)
    try:
        json.dumps(value, ensure_ascii=False).encode("utf-8")
    except (UnicodeEncodeError, RecursionError) as exc:
        raise QataError(Code.INVALID_ARGUMENTS, NOT_JSON) from exc
    return value
