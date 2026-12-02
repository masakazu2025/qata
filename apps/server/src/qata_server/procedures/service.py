"""手順の一つ一つの振る舞い（作る・一覧・読む・直す・消す・再生）。

MCP と REST が同じ関数を呼ぶ。保存は同期なので、スレッドで呼ぶ
（docs/adr/0014-procedure-storage.md）。再生は docs/design/procedure-run.md、
呼び出しの確かめと消すときの断りは docs/design/procedure-call.md、
渡す値は docs/design/procedure-values.md。
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Collection, Mapping
from dataclasses import replace
from typing import Any

import anyio
import anyio.to_thread

from .. import log
from ..errors import Code, QataError
from ..operations.execute import OperationAgent
from ..operations.wait import Clock, MonotonicClock
from .calls import check_calls, direct_callers
from .failures import already_exists, in_use, not_found
from .model import Procedure, RunResult, Summary, is_valid_name
from .plan import RunStoppedError, StepFailedError, build_plan
from .playback import Playback
from .run import play
from .storage import ProcedureStore
from .stored_calls import Snapshot
from .values import mismatch, mismatch_message, value_types

logger = logging.getLogger(__name__)


def _warned(snapshot: Snapshot) -> Snapshot:
    """読めない手順があれば、警告を出して、そのまま返す。"""
    for name in sorted(snapshot.unreadable):
        # 倒して続けたこと。名前は、決まりに合うものだけ載せる（CALL-LOG-03）
        shown = name if is_valid_name(name) else None
        with log.add_context(**({"procedure": shown} if shown else {})):
            logger.warning("保存先に読めない手順がある")
    return snapshot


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
        return _warned(await anyio.to_thread.run_sync(self._store.snapshot))

    def read_graph_now(self) -> Snapshot:
        """read_graph と同じものを、間にほかの呼び出しを入れずに読む。

        再生の前に使う（ADR 0019）。
        """
        return _warned(self._store.snapshot())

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
            await self._rename(name, new_name)

    async def rename_and_read(self, name: str, new_name: str) -> Procedure:
        """名前を直して、直した後の中身を返す（REST。docs/adr/0022）。

        直す前に読むので、手順がない・読めないときは、名前を直さない。
        """
        async with self._writes:
            before = await self.get(name)
            await self._rename(name, new_name)
        return replace(before, name=new_name)

    async def _rename(self, name: str, new_name: str) -> None:
        """名前を直す。書き込みの順番待ち（_writes）の中で呼ぶ。"""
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

    async def run(
        self, name: str, values: Mapping[str, Any] | None = None
    ) -> RunResult:
        """手順を先頭から順に実行する。

        止まったら RunStoppedError（procedure_step_failed）を投げる。

        values は、パラメータに渡す値（形は確かめ済み）。
        """
        # 再生中なら、手順を読む前に procedure_running で断る（PLAY-STATE-07）
        self.playback.ensure_idle()
        # ここから begin までは await を置かない。見てから再生中にするまでの間に
        # ほかの呼び出しを入れず、断るときは再生中を作らない（ADR 0019）
        # 呼び出しをたどって届く手順も含め、始めに一度だけ読む（RUN-RULE-01）
        graph = self.read_graph_now()
        given = dict(values or {})
        count = len(self._runnable(name, graph, given).operations)
        with self.playback.begin(name):
            try:
                plan = build_plan(
                    name, graph.procedures, self._key_names(), graph.unreadable, given
                )
                return await play(name, count, plan, self._agent, self._clock)
            except StepFailedError as failed:
                raise RunStoppedError(failed, count) from failed.__cause__

    def _runnable(
        self, name: str, graph: Snapshot, values: Mapping[str, Any]
    ) -> Procedure:
        """再生する手順。ない・読めない・values が合わないなら投げる。"""
        if name in graph.unreadable:
            raise ValueError("保存した手順が読めない")  # internal_error（RUN-CAUSE-08）
        if name not in graph.procedures:
            raise not_found(name)
        procedure = graph.procedures[name]
        detail = mismatch(procedure.parameters, value_types(values))
        if detail:
            code = Code.PROCEDURE_VALUES_MISMATCH
            with log.add_context(procedure=name, code=code):
                logger.info("値が合わないので再生を断った（%s）", detail)
            raise QataError(code, mismatch_message(name, detail))
        return procedure
