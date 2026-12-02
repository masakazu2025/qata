"""手順の再生の中身：確かめ済みの操作の並びを、先頭から順に実行する。

ProcedureService.run が、手順を読んで build_plan（plan.py）で確かめたあとに呼ぶ。
図や表は docs/design/procedure-run.md と procedure-call.md。
"""

from __future__ import annotations

import logging

import anyio
import anyio.lowlevel

from .. import log
from ..errors import QataError, to_code
from ..operations.execute import OperationAgent, Step, execute
from ..operations.model import WAIT
from ..operations.wait import Clock, wait_at_least
from .model import RunResult
from .plan import Frame, PlanStep, path_text, step_failed

logger = logging.getLogger(__name__)


async def play(
    name: str, count: int, plan: list[PlanStep], agent: OperationAgent, clock: Clock
) -> RunResult:
    """確かめ済みの操作を先頭から順に実行する。止まったら QataError を投げる。

    name と count は、run_procedure で指した手順の名前と、そこに書いた操作の個数。
    取り消されたら、次の操作に進まずに止め、取り消しの例外をそのまま投げる（PLAY-STOP）。
    """
    with log.add_context(procedure=name):
        logger.info("手順の再生を始める（操作 %d 個）", count)
        images: list[bytes] = []
        done: tuple[Frame, ...] = ()
        try:
            for item in plan:
                # 手順を読む間に取り消されていたら、一つ目の前でも止まる（PLAY-STOP-09）
                await anyio.lowlevel.checkpoint_if_cancelled()
                _log_calls(done, item.frames)
                image = await _run_step(item, agent, clock)
                if image is not None:
                    images.append(image)
                done = item.frames
                # 取り消されていたら、ここで止まる（PLAY-STOP-02・03）
                await anyio.lowlevel.checkpoint_if_cancelled()
        except anyio.get_cancelled_exc_class():
            logger.info("取り消しにより再生を止めた（%s）", _after(done))
            raise
        _log_calls(done, ())
        logger.info("手順の再生が終わった")
    return RunResult(name, count, tuple(images))


def _after(done: tuple[Frame, ...]) -> str:
    """どの操作の後で止めたか。終わった操作がなければ 0 番目（CALL-PATH-04）。"""
    return f"{path_text(done)}の後" if done else "0 番目の操作の後"


def _log_calls(before: tuple[Frame, ...], after: tuple[Frame, ...]) -> None:
    """前の操作から次の操作に移るときの、呼ばれる手順から出た・入ったことのログ（CALL-LOG）。"""
    left, entered = before[:-1], after[:-1]
    common = 0
    while common < min(len(left), len(entered)) and left[common] == entered[common]:
        common += 1
    for level in range(len(left), common, -1):
        _log_call("呼ばれる手順から出た", before, level)
    for level in range(common + 1, len(entered) + 1):
        _log_call("呼ばれる手順に入った", after, level)


def _log_call(text: str, frames: tuple[Frame, ...], level: int) -> None:
    """frames の level 段目までが呼び出しで、その先の手順に入った・出た。"""
    with log.add_context(procedure=frames[level].procedure):
        logger.info("%s（%s）", text, path_text(frames[:level]))


async def _run_step(
    item: PlanStep, agent: OperationAgent, clock: Clock
) -> bytes | None:
    here = item.frames[-1]
    with log.add_context(
        step=here.number, operation=item.step.name, procedure=here.procedure
    ):
        logger.info("操作を実行する")
        try:
            with log.hide_values(hide=item.is_substituted):
                image = await _do(item.step, agent, clock)
        except Exception as exc:  # どの失敗も、止まった操作の結果にする
            code, message = to_code(exc)
            with log.add_context(code=code):
                if isinstance(exc, QataError):
                    logger.error("手順の再生が途中で止まった")
                elif item.is_substituted:
                    # 例外の文に、渡した値が入りうる（VAL-HIDE-05）
                    logger.error("操作で予期しないエラー（%s）", type(exc).__name__)
                else:
                    logger.error("操作で予期しないエラー", exc_info=exc)
            raise step_failed(item.frames, code, message) from exc
        logger.info("操作を実行した")
        return image


async def _do(step: Step, agent: OperationAgent, clock: Clock) -> bytes | None:
    if step.name == WAIT and step.milliseconds is not None:
        logger.info("待つ（%s ミリ秒）", log.shown(step.milliseconds))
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
