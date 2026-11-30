"""qata-agent の応答を読む。

図や表は docs/design/agent-client.md（AGT-COMB・AGT-PRESS・AGT-RANGE）。
"""

from __future__ import annotations

import json
import logging
from collections.abc import Mapping
from dataclasses import dataclass
from http import HTTPStatus
from typing import Any, cast

import httpx

from ..errors import Code, QataError

logger = logging.getLogger(__name__)

# 読む応答の大きさの上限（バイト）。理由は docs/adr/0005-agent-response-limit.md
MAX_PNG_BYTES = 64 * 1024 * 1024
MAX_PROBLEM_BYTES = 64 * 1024

# 文に書く Content-Encoding の値の長さの上限（文字）
MAX_ENCODING_CHARS = 40

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


class TooLargeError(Exception):
    pass


@dataclass(frozen=True)
class Reply:
    """qata-agent の応答。本文は、読むと決めたときだけ入れる（ほかは空）。"""

    status: int
    headers: httpx.Headers
    body: bytes

    @property
    def encoding(self) -> str:
        return self.headers.get("content-encoding", "").strip()

    @property
    def is_compressed(self) -> bool:
        return self.encoding.lower() not in ("", "identity")


def is_other_success(status: int) -> bool:
    """200 のほかの 2xx か。"""
    return HTTPStatus.OK < status < HTTPStatus.MULTIPLE_CHOICES


async def read_limited(response: httpx.Response, limit: int) -> bytes:
    """応答の本文を、上限を超えない分だけ読む。超えたら TooLargeError。"""
    length = response.headers.get("content-length", "")
    if length.isdigit() and int(length) > limit:
        raise TooLargeError
    body = bytearray()
    async for chunk in response.aiter_bytes():
        body += chunk
        if len(body) > limit:
            raise TooLargeError
    return bytes(body)


async def read_reply(response: httpx.Response, max_ok_bytes: int) -> Reply:
    """本文を読むかを決めて読む。200 の本文が上限を超えたら TooLargeError。"""
    status, headers = response.status_code, response.headers
    if Reply(status, headers, b"").is_compressed or is_other_success(status):
        # 圧縮した本文は読まず、展開もしない。200 のほかの 2xx は、本文を見ない
        return Reply(status, headers, b"")
    if status == HTTPStatus.OK:
        return Reply(status, headers, await read_limited(response, max_ok_bytes))
    try:
        body = await read_limited(response, MAX_PROBLEM_BYTES)
    except TooLargeError:
        # 大きすぎるエラーの本文は読まず、ステータスだけで返す
        body = b""
    return Reply(status, headers, body)


def extract_screenshot(reply: Reply, place: str) -> bytes:
    """読んだ応答から PNG を取り出す。取り出せなければ QataError。"""
    check_reply(
        reply, place, {Code.SCREENSHOT_FAILED: "qata-agent が画面を撮れなかった"}
    )
    return _png(reply, place)


def check_reply(reply: Reply, place: str, passthrough: Mapping[Code, str]) -> None:
    """200 でなければ QataError にして投げる（圧縮・200 のほかの 2xx・エラー）。

    qata-agent の code が passthrough にあれば、その code で qata-agent の説明を返す。
    説明がなければ、passthrough のその code の文（決まった説明）。
    """
    if reply.is_compressed:
        # 相手の値なので、長さを決めて書く
        shown = reply.encoding[:MAX_ENCODING_CHARS]
        if len(reply.encoding) > MAX_ENCODING_CHARS:
            shown += "…"
        logger.debug("qata-agent の応答が圧縮されている：%s", shown)
        raise QataError(
            Code.AGENT_ERROR,
            f"{place}の応答が圧縮されている（Content-Encoding {shown}）",
        )
    if reply.status == HTTPStatus.OK:
        return
    if is_other_success(reply.status):
        logger.debug("qata-agent が思っていない応答を返した：HTTP %s", reply.status)
        raise QataError(
            Code.AGENT_ERROR,
            f"{place}が思っていない応答を返した（HTTP {reply.status}）",
        )
    raise _failure(reply, place, passthrough)


def _png(reply: Reply, place: str) -> bytes:
    media_type = reply.headers.get("content-type", "").split(";")[0].strip()
    # 型の名前は、大文字・小文字を区別しない
    if media_type.lower() != "image/png" or not reply.body.startswith(PNG_SIGNATURE):
        logger.debug("qata-agent の応答が PNG でない：%s", media_type)
        raise QataError(
            Code.AGENT_ERROR,
            f"{place}の応答が PNG でない"
            f"（HTTP 200、content-type {media_type or 'なし'}）",
        )
    return reply.body


def json_fields(reply: Reply, place: str) -> dict[str, Any] | None:
    """200 の JSON の本文を、オブジェクトとして読む。

    content-type が JSON でなければ QataError。JSON のオブジェクトでなければ None。
    """
    media_type = reply.headers.get("content-type", "").split(";")[0].strip()
    # 型の名前は、大文字・小文字を区別しない
    if media_type.lower() != "application/json":
        logger.debug("qata-agent の応答が JSON でない：%s", media_type)
        raise QataError(
            Code.AGENT_ERROR,
            f"{place}の応答が契約の形でない"
            f"（HTTP 200、content-type {media_type or 'なし'}）",
        )
    try:
        data: object = json.loads(reply.body)
    except ValueError:
        return None
    return cast("dict[str, Any]", data) if isinstance(data, dict) else None


def out_of_contract(place: str) -> QataError:
    """200 の本文が契約の形でないときの QataError。"""
    logger.debug("qata-agent の応答が契約の形でない")
    return QataError(Code.AGENT_ERROR, f"{place}の応答が契約の形でない（HTTP 200）")


def _failure(reply: Reply, place: str, passthrough: Mapping[Code, str]) -> QataError:
    problem = read_problem(reply.body)
    code = problem.get("code")
    detail = problem.get("detail") or problem.get("title")
    for known, fallback in passthrough.items():
        if code == known:
            return QataError(known, str(detail) if detail else fallback)
    logger.debug("qata-agent がエラーを返した：HTTP %s、code %r", reply.status, code)
    where = f"HTTP {reply.status}"
    if isinstance(code, str):
        where += f"、code {code}"
    message = f"{place}がエラーを返した（{where}）"
    if detail:
        message += f"\n{detail}"
    return QataError(Code.AGENT_ERROR, message)


def read_problem(body: bytes) -> dict[str, Any]:
    """エラーの応答を Problem として読む。読めなければ空にする。"""
    try:
        data = json.loads(body)
    except ValueError:
        return {}
    return cast("dict[str, Any]", data) if isinstance(data, dict) else {}
