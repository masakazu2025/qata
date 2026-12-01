"""手順の一つ一つの振る舞い（作る・一覧・読む・直す・消す・再生）。

MCP の口が同じ関数を呼ぶ（将来 REST からも）。保存は同期なので、スレッドで呼ぶ
（docs/adr/0014-procedure-storage.md）。再生は docs/design/procedure-run.md。
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Collection
from typing import Protocol, cast

import anyio.to_thread

from .. import log
from ..errors import Code, QataError, to_code
from ..operations.execute import OperationAgent, Step, execute
from ..operations.model import names_text
from .model import (
    OPERATION,
    Procedure,
    RenameResult,
    RunResult,
    Summary,
    check_operation,
    is_valid_name,
)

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
    ) -> None:
        self._store = store
        self._agent = agent
        self._key_names = key_names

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
        procedure = await self.get(name)  # 始めに一度だけ読む（RUN-RULE-01）
        steps = self._check_all(procedure)
        with log.add_context(procedure=name):
            logger.info("手順の再生を始める（操作 %d 個）", len(steps))
            images: list[bytes] = []
            for number, step in enumerate(steps, start=1):
                image = await self._run_step(name, number, step)
                if image is not None:
                    images.append(image)
            logger.info("手順の再生が終わった")
        return RunResult(name, len(steps), tuple(images))

    def _check_all(self, procedure: Procedure) -> list[Step]:
        """すべての操作を今の決まりで確かめ直す。一つも実行する前に（RUN-CHECK）。"""
        names = self._key_names()
        steps: list[Step] = []
        for number, operation in enumerate(procedure.operations, start=1):
            try:
                steps.append(check_operation(operation, names)[0])
            except QataError as exc:
                raise step_failed(
                    procedure.name, number, shown(operation), exc.code, exc.message
                ) from exc
        return steps

    async def _run_step(self, name: str, number: int, step: Step) -> bytes | None:
        with log.add_context(step=number, operation=step.name):
            logger.info("操作を実行する")
            try:
                image = await execute(step, self._agent)
            except Exception as exc:  # どの失敗も、止まった操作の結果にする
                code, message = to_code(exc)
                with log.add_context(code=code):
                    if isinstance(exc, QataError):
                        logger.error("手順の再生が途中で止まった")
                    else:
                        logger.error("操作で予期しないエラー", exc_info=exc)
                raise step_failed(name, number, step.name, code, message) from exc
            logger.info("操作を実行した")
            return image


def shown(operation: object) -> str:
    """止まった操作の名前。保存した中身が決まりから外れていても、短く出す。"""
    if isinstance(operation, dict):
        fields = cast("dict[str, object]", operation)
        value = fields.get(OPERATION)
        if isinstance(value, str):
            return names_text([value])
    return "不明"


def step_failed(
    name: str, number: int, operation: str, code: Code, message: str
) -> QataError:
    text = f"手順 {name} の {number} 番目の操作（{operation}）で止まった：{code}"
    if message:
        text += f"\n{message}"
    return QataError(Code.PROCEDURE_STEP_FAILED, text)
