"""qata-agent の POST /key-press の応答を見分ける。

図や表は docs/design/agent-client.md の「キーを押す応答の見分け」
（AGT-PRESS・AGT-RANGE-05）。
"""

from __future__ import annotations

import logging

from .. import log
from ..errors import Code, QataError
from .response import (
    MAX_PROBLEM_BYTES,
    Reply,
    check_reply,
    json_fields,
    out_of_contract,
)

logger = logging.getLogger(__name__)

# 押せた応答（200）の本文の上限（バイト）。エラーの本文と同じにする（AGT-RANGE-05）
MAX_KEY_PRESS_BYTES = MAX_PROBLEM_BYTES


def check_key_press(reply: Reply, key: str, place: str) -> None:
    """読んだ応答が、送ったキーを押せたものか確かめる。違えば QataError。"""
    check_reply(reply, place, {Code.INPUT_FAILED: "qata-agent がキーを押せなかった"})
    fields = json_fields(reply, place)
    pressed = fields.get("key") if fields is not None else None
    if fields is None or set(fields) != {"key"} or not isinstance(pressed, str):
        raise out_of_contract(place)
    if pressed != key:
        # 相手の値は長さも中身も決まっていないので、載せない
        logger.debug("qata-agent が、送ったキー %s と違うキーを返した", log.shown(key))
        raise QataError(
            Code.AGENT_ERROR,
            f"{place}が、送ったキー（{log.shown(key)}）と違うキーを押したと返した",
        )
