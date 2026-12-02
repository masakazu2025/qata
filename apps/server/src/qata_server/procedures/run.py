"""手順の再生の中身：操作を確かめ直し、先頭から順に実行する。

ProcedureService.run が、手順を読んだあとに呼ぶ。図や表は docs/design/procedure-run.md。
"""

from __future__ import annotations

import logging
from collections.abc import Collection
from typing import cast

import anyio
import anyio.lowlevel

from .. import log
from ..errors import Code, QataError, to_code
from ..operations.execute import OperationAgent, Step, execute
from ..operations.model import WAIT, names_text
from ..operations.wait import Clock, wait_at_least
from .model import OPERATION, Procedure, RunResult, check_operation

logger = logging.getLogger(__name__)


def check_all(procedure: Procedure, key_names: Collection[str]) -> list[Step]:
    """すべての操作を今の決まりで確かめ直す。一つも実行する前に（RUN-CHECK）。"""
    steps: list[Step] = []
    for number, operation in enumerate(procedure.operations, start=1):
        try:
            steps.append(check_operation(operation, key_names)[0])
        except QataError as exc:
            raise step_failed(
                procedure.name, number, shown(operation), exc.code, exc.message
            ) from exc
    return steps


async def play(
    name: str, steps: list[Step], agent: OperationAgent, clock: Clock
) -> RunResult:
    """確かめ済みの操作を先頭から順に実行する。止まったら QataError を投げる。

    取り消されたら、次の操作に進まずに止め、取り消しの例外をそのまま投げる（PLAY-STOP）。
    """
    with log.add_context(procedure=name):
        logger.info("手順の再生を始める（操作 %d 個）", len(steps))
        images: list[bytes] = []
        finished = 0
        try:
            for number, step in enumerate(steps, start=1):
                # 手順を読む間に取り消されていたら、一つ目の前でも止まる（PLAY-STOP-09）
                await anyio.lowlevel.checkpoint_if_cancelled()
                image = await _run_step(name, number, step, agent, clock)
                if image is not None:
                    images.append(image)
                finished = number
                # 取り消されていたら、ここで止まる（PLAY-STOP-02・03）
                await anyio.lowlevel.checkpoint_if_cancelled()
        except anyio.get_cancelled_exc_class():
            logger.info("取り消しにより再生を止めた（%d 番目の操作の後）", finished)
            raise
        logger.info("手順の再生が終わった")
    return RunResult(name, len(steps), tuple(images))


async def _run_step(
    name: str, number: int, step: Step, agent: OperationAgent, clock: Clock
) -> bytes | None:
    with log.add_context(step=number, operation=step.name):
        logger.info("操作を実行する")
        try:
            image = await _do(step, agent, clock)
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


async def _do(step: Step, agent: OperationAgent, clock: Clock) -> bytes | None:
    if step.name == WAIT and step.milliseconds is not None:
        logger.info("待つ（%d ミリ秒）", step.milliseconds)
        await wait_at_least(step.milliseconds, clock)  # 取り消されたら、やめる
        return None
    # qata-agent を呼ぶ途中は、取り消されても切らず、終わるのを待つ（PLAY-STOP-02）
    try:
        with anyio.CancelScope(shield=True):
            return await execute(step, agent)
    except Exception:
        # 取り消し済みなら、失敗ではなく取り消しとして止める（PLAY-STOP-12）
        await anyio.lowlevel.checkpoint_if_cancelled()
        raise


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
