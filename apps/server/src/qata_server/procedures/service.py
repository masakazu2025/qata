"""手順の一つ一つの振る舞い（作る・一覧・読む・直す・消す・再生）。

MCP の口が同じ関数を呼ぶ（将来 REST からも）。保存は同期なので、スレッドで呼ぶ
（docs/adr/0014-procedure-storage.md）。再生は docs/design/procedure-run.md。
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Collection
from typing import Protocol

import anyio.to_thread

from .. import log
from ..errors import Code, QataError
from ..operations.execute import OperationAgent
from ..operations.wait import Clock, MonotonicClock
from .model import (
    Procedure,
    RenameResult,
    RunResult,
    Summary,
    is_valid_name,
)
from .playback import Playback
from .run import check_all, play

logger = logging.getLogger(__name__)


class ProcedureStore(Protocol):
    def insert(self, procedure: Procedure) -> bool: ...

    def get(self, name: str) -> Procedure | None: ...

    def summaries(self) -> list[Summary]: ...

    def replace(self, procedure: Procedure) -> bool: ...

    def rename(self, name: str, new_name: str) -> RenameResult: ...

    def remove(self, name: str) -> bool: ...


def not_found(name: str) -> QataError:
    """名前は、決まりに合うものだけ載せる（PROC-RANGE-07）。"""
    if is_valid_name(name):
        return QataError(Code.PROCEDURE_NOT_FOUND, f"手順 {name} がない")
    return QataError(
        Code.PROCEDURE_NOT_FOUND, "その名前の手順はない（名前の決まりに合わない）"
    )


class ProcedureService:
    def __init__(
        self,
        store: ProcedureStore,
        agent: OperationAgent,
        key_names: Callable[[], Collection[str]],
        playback: Playback | None = None,
        clock: Clock | None = None,
    ) -> None:
        self._store = store
        self._agent = agent
        self._key_names = key_names
        # 再生中かどうかは qata-server に一つ。ツールの断りも同じものを見る（ADR 0016）
        self.playback = playback if playback is not None else Playback()
        self._clock = clock if clock is not None else MonotonicClock()

    async def create(self, procedure: Procedure) -> None:
        if not await anyio.to_thread.run_sync(self._store.insert, procedure):
            raise QataError(
                Code.PROCEDURE_ALREADY_EXISTS, f"手順 {procedure.name} がもうある"
            )
        with log.add_context(procedure=procedure.name):
            logger.info("手順を保存した")

    async def list(self) -> list[Summary]:
        return await anyio.to_thread.run_sync(self._store.summaries)

    async def get(self, name: str) -> Procedure:
        procedure = await anyio.to_thread.run_sync(self._store.get, name)
        if procedure is None:
            raise not_found(name)
        return procedure

    async def update(self, procedure: Procedure) -> None:
        if not await anyio.to_thread.run_sync(self._store.replace, procedure):
            raise not_found(procedure.name)
        with log.add_context(procedure=procedure.name):
            logger.info("手順を直した")

    async def rename(self, name: str, new_name: str) -> None:
        result = await anyio.to_thread.run_sync(self._store.rename, name, new_name)
        if result == "missing":
            raise not_found(name)
        if result == "exists":
            raise QataError(
                Code.PROCEDURE_ALREADY_EXISTS, f"手順 {new_name} がもうある"
            )
        with log.add_context(procedure=new_name):
            logger.info("手順の名前を直した")

    async def delete(self, name: str) -> None:
        if not await anyio.to_thread.run_sync(self._store.remove, name):
            raise not_found(name)
        with log.add_context(procedure=name):
            logger.info("手順を消した")

    async def run(self, name: str) -> RunResult:
        """手順を先頭から順に実行する。止まったら procedure_step_failed を投げる。"""
        # 再生中なら、手順を読む前に procedure_running で断る（PLAY-STATE-07）
        with self.playback.begin(name):
            procedure = await self.get(name)  # 始めに一度だけ読む（RUN-RULE-01）
            steps = check_all(procedure, self._key_names())
            return await play(name, steps, self._agent, self._clock)
