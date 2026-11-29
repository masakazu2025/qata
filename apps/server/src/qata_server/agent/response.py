"""qata-agent の応答を読む。

図や表は docs/design/agent-client.md（AGT-COMB・AGT-RANGE）。
"""

from __future__ import annotations

import json
from typing import Any

import httpx

# 読む応答の大きさの上限（バイト）。理由は docs/adr/0005-agent-response-limit.md
MAX_PNG_BYTES = 64 * 1024 * 1024
MAX_PROBLEM_BYTES = 64 * 1024

# 文に書く Content-Encoding の値の長さの上限（文字）
MAX_ENCODING_CHARS = 40

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


class TooLarge(Exception):
    pass


async def read_limited(response: httpx.Response, limit: int) -> bytes:
    """応答の本文を、上限を超えない分だけ読む。超えたら TooLarge。"""
    length = response.headers.get("content-length", "")
    if length.isdigit() and int(length) > limit:
        raise TooLarge
    body = bytearray()
    async for chunk in response.aiter_bytes():
        body += chunk
        if len(body) > limit:
            raise TooLarge
    return bytes(body)


def read_problem(body: bytes) -> dict[str, Any]:
    """エラーの応答を Problem として読む。読めなければ空にする。"""
    try:
        data = json.loads(body)
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}
