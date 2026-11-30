"""qata-agent の POST /key-press の応答を見分ける。

図や表は docs/design/agent-client.md の「キーを押す応答の見分け」
（AGT-PRESS・AGT-RANGE-05）。
"""

from __future__ import annotations

import json
import logging
from typing import Any, cast

from ..errors import Code, QataError
from .response import MAX_PROBLEM_BYTES, Reply, check_reply

logger = logging.getLogger(__name__)

# 押せた応答（200）の本文の上限（バイト）。エラーの本文と同じにする（AGT-RANGE-05）
MAX_KEY_PRESS_BYTES = MAX_PROBLEM_BYTES


def check_key_press(reply: Reply, key: str, place: str) -> None:
    """読んだ応答が、送ったキーを押せたものか確かめる。違えば QataError。"""
    check_reply(reply, place, Code.INPUT_FAILED, "qata-agent がキーを押せなかった")
    media_type = reply.headers.get("content-type", "").split(";")[0].strip()
    # 型の名前は、大文字・小文字を区別しない
    if media_type.lower() != "application/json":
        logger.debug("qata-agent の応答が JSON でない：%s", media_type)
        raise QataError(
            Code.AGENT_ERROR,
            f"{place}の応答が契約の形でない"
            f"（HTTP 200、content-type {media_type or 'なし'}）",
        )
    pressed = _pressed_key(reply.body)
    if pressed is None:
        logger.debug("qata-agent の応答が契約の形でない")
        raise QataError(Code.AGENT_ERROR, f"{place}の応答が契約の形でない（HTTP 200）")
    if pressed != key:
        # 相手の値は長さも中身も決まっていないので、載せない
        logger.debug("qata-agent が、送ったキー %s と違うキーを返した", key)
        raise QataError(
            Code.AGENT_ERROR,
            f"{place}が、送ったキー（{key}）と違うキーを押したと返した",
        )


def _pressed_key(body: bytes) -> str | None:
    """本文が {"key": <文字>} だけなら、その文字。ほかは None。"""
    try:
        data: object = json.loads(body)
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    fields = cast("dict[str, Any]", data)
    pressed = fields.get("key")
    if set(fields) != {"key"} or not isinstance(pressed, str):
        return None
    return pressed
