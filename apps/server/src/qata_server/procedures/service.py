"""手順の一つ一つの振る舞い（作る・一覧・読む・直す・消す・再生）。

MCP の口が同じ関数を呼ぶ（将来 REST からも）。保存は同期なので、スレッドで呼ぶ
（docs/adr/0014-procedure-storage.md）。再生は docs/design/procedure-run.md、
呼び出しの確かめと消すときの断りは docs/design/procedure-call.md。
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Collection
from typing import Protocol

import anyio
import anyio.to_thread

from .. import log
from ..errors import Code, QataError
from ..operations.execute import OperationAgent
from ..operations.wait import Clock, MonotonicClock
from .calls import check_calls, direct_callers
from .model import (
    Procedure,
    RenameResult,
    RunResult,
    Summary,
    is_valid_name,
)
from .plan import build_plan
from .playback import Playback
from .run import play
from .stored_calls import Snapshot

logger = logging.getLogger(__name__)


class ProcedureStore(Protocol):
    def insert(self, procedure: Procedure) -> bool: ...

    def get(self, name: str) -> Procedure | None: ...

    def snapshot(self) -> Snapshot: ...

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


def already_exists(name: str) -> QataError:
    return QataError(Code.PROCEDURE_ALREADY_EXISTS, f"手順 {name} がもうある")


MAX_SHOWN_CALLERS = 20


def in_use(name: str, callers: list[str]) -> QataError:
    """呼んでいる手順の名前を、コードポイントの順に並べる（多いときは切る。CALL-DEL-02）。"""
    shown = "、".join(f"「{one}」" for one in callers[:MAX_SHOWN_CALLERS])
    if len(callers) > MAX_SHOWN_CALLERS:
        shown += f" ほか {len(callers) - MAX_SHOWN_CALLERS} 個"
    return QataError(
        Code.PROCEDURE_IN_USE,
        f"手順 {name} は、ほかの手順から呼ばれている（呼んでいる手順：{shown}）",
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
        # 確かめと保存の間に、ほかの保存・名前の直し・消すを入れない（CALL-SAVE-01）
        self._writes = anyio.Lock()

    async def read_graph(self) -> Snapshot:
        """すべての手順を、名前をキーにして一度に読む（読めない手順は名前だけ）。"""
        snapshot = await anyio.to_thread.run_sync(self._store.snapshot)
        for name in sorted(snapshot.unreadable):
            # 倒して続けたこと。名前は、決まりに合うものだけ載せる（CALL-LOG-03）
            shown = name if is_valid_name(name) else None
            with log.add_context(**({"procedure": shown} if shown else {})):
                logger.warning("保存先に読めない手順がある")
        return snapshot

    async def create(self, procedure: Procedure) -> None:
        async with self._writes:
            graph = await self.read_graph()
            if graph.has(procedure.name):
                raise already_exists(procedure.name)
            self._check_calls(procedure, graph)
            if not await anyio.to_thread.run_sync(self._store.insert, procedure):
                raise already_exists(procedure.name)
        with log.add_context(procedure=procedure.name):
            logger.info("手順を保存した")

    def _check_calls(self, procedure: Procedure, graph: Snapshot) -> None:
        """呼び出しの確かめ。当たったら、断ったことをログに出して投げる（CALL-LOG-02）。"""
        try:
            check_calls(procedure, graph.procedures, graph.unreadable)
        except QataError as exc:
            with log.add_context(procedure=procedure.name, code=exc.code):
                logger.info("保存の確かめで断った")
            raise

    async def list(self) -> list[Summary]:
        return await anyio.to_thread.run_sync(self._store.summaries)

    async def get(self, name: str) -> Procedure:
        procedure = await anyio.to_thread.run_sync(self._store.get, name)
        if procedure is None:
            raise not_found(name)
        return procedure

    async def update(self, procedure: Procedure) -> None:
        async with self._writes:
            graph = await self.read_graph()
            if not graph.has(procedure.name):
                raise not_found(procedure.name)
            self._check_calls(procedure, graph)
            if not await anyio.to_thread.run_sync(self._store.replace, procedure):
                raise not_found(procedure.name)
        with log.add_context(procedure=procedure.name):
            logger.info("手順を直した")

    async def rename(self, name: str, new_name: str) -> None:
        async with self._writes:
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
        async with self._writes:
            graph = await self.read_graph()
            if not graph.has(name):
                raise not_found(name)
            # 読めない手順も消せる（ツールから直せるように。CALL-CAUSE-08）
            users = (
                []
                if name in graph.unreadable
                else direct_callers(graph.procedures, name)
            )
            if users:
                raise in_use(name, users)
            if not await anyio.to_thread.run_sync(self._store.remove, name):
                raise not_found(name)
        with log.add_context(procedure=name):
            logger.info("手順を消した")

    async def run(self, name: str) -> RunResult:
        """手順を先頭から順に実行する。止まったら procedure_step_failed を投げる。"""
        # 再生中なら、手順を読む前に procedure_running で断る（PLAY-STATE-07）
        with self.playback.begin(name):
            # 呼び出しをたどって届く手順も含め、始めに一度だけ読む（RUN-RULE-01）
            graph = await self.read_graph()
            if name in graph.unreadable:
                raise ValueError(
                    "保存した手順が読めない"
                )  # internal_error（RUN-CAUSE-08）
            if name not in graph.procedures:
                raise not_found(name)
            plan = build_plan(
                name, graph.procedures, self._key_names(), graph.unreadable
            )
            count = len(graph.procedures[name].operations)
            return await play(name, count, plan, self._agent, self._clock)
