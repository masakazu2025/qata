"""qata-agent の POST /tap の応答を見分ける。

図や表は docs/design/agent-client.md の「タップする応答の見分け」
（AGT-TAP・AGT-RANGE-06）。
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

# タップできた応答（200）の本文の上限（バイト）。エラーの本文と同じ（AGT-RANGE-06）
MAX_TAP_BYTES = MAX_PROBLEM_BYTES

# qata-agent のエラーのうち、そのまま通すものと、説明がないときの文（AGT-TAP-06〜11）
PASSTHROUGH = {
    Code.INPUT_FAILED: "qata-agent がタップできなかった",
    Code.POSITION_OUT_OF_SCREEN: "位置が画面の外",
}


def check_tap(reply: Reply, x: int, y: int, place: str) -> None:
    """読んだ応答が、送った位置をタップできたものか確かめる。違えば QataError。"""
    check_reply(reply, place, PASSTHROUGH)
    fields = json_fields(reply, place)
    if fields is None or set(fields) != {"x", "y"}:
        raise out_of_contract(place)
    tapped = (fields["x"], fields["y"])
    # 真偽は int の一種なので、型そのもので見る
    if not all(type(value) is int for value in tapped):
        raise out_of_contract(place)
    if tapped != (x, y):
        # 相手の値は載せない（AGT-PRESS-04 と同じ決め方）
        sent = f"({log.shown(x)}, {log.shown(y)})"
        logger.debug("qata-agent が、送った位置 %s と違う位置を返した", sent)
        raise QataError(
            Code.AGENT_ERROR,
            f"{place}が、送った位置（{sent}）と違う位置をタップしたと返した",
        )
