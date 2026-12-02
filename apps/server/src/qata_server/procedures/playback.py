"""再生中かどうか（qata-server 全体で一つ）。図や表は docs/design/playback.md。

見ることと再生中にすることの間に await を置かないので、一つのイベントループの中では、
ほかの呼び出しが間に入らない（PLAY-RACE-01）。ロックは要らない。
"""

from __future__ import annotations

import logging
from collections.abc import Generator
from contextlib import contextmanager

from .. import log
from ..errors import Code, QataError
from .model import is_valid_name

logger = logging.getLogger(__name__)

# 名前の決まりに合わない名前の再生中に、説明の形を崩さないための言い方（PLAY-FORM-03）
UNSHOWN_NAME = "（名前の決まりに合わない名前）"


class Playback:
    def __init__(self) -> None:
        self._name: str | None = None

    @property
    def is_running(self) -> bool:
        return self._name is not None

    def ensure_idle(self) -> None:
        """再生中なら、procedure_running を投げる（PLAY-STATE-05）。"""
        if self._name is None:
            return
        with log.add_context(procedure=self._name, code=Code.PROCEDURE_RUNNING):
            logger.info("再生中なので断った")
        raise QataError(
            Code.PROCEDURE_RUNNING,
            f"手順 {self._name} を再生している。再生が終わってから呼び直す",
        )

    @contextmanager
    def begin(self, name: str) -> Generator[None]:
        """再生中でなければ、その場で再生中にする。終わったら、どう終わっても解く。

        再生中なら procedure_running を投げ、再生中を作らない（PLAY-STATE-07）。
        再生中の名前は、始めたときの名前のまま持つ（PLAY-FORM-02）。
        """
        self.ensure_idle()
        self._name = name if is_valid_name(name) else UNSHOWN_NAME
        try:
            yield
        finally:
            self._name = None
