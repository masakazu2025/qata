"""操作（手順の中の一段）を、確かめて、実行する。

手順の保存（確かめるだけ）と再生（確かめて実行する）が、同じ関数を使う。操作は、同じ名前の
ツール（take_screenshot・press_key・tap_screen）と同じ決まりで確かめ、同じ部品の同じ関数で
実行する。
図や表は docs/design/procedure-run.md の RUN-STEP と、procedures.md の PROC-ARGS。
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass
from typing import Any, Protocol

from .model import (
    PRESS_KEY,
    TAKE_SCREENSHOT,
    TAP_SCREEN,
    WAIT,
    ScreenPosition,
    parse_key_arguments,
    parse_position_arguments,
    parse_screenshot_arguments,
    parse_wait_arguments,
)

# 手順に書ける操作の名前。操作を足すときは、ここと prepare() と execute() に足す。
# wait は同じ名前のツールがなく、qata-agent を呼ばない（execute() は通らず、再生が待つ）
OPERATION_NAMES = (TAKE_SCREENSHOT, PRESS_KEY, TAP_SCREEN, WAIT)


class OperationAgent(Protocol):
    """操作が使う、qata-agent を呼ぶ部品。"""

    async def get_screenshot(self) -> bytes: ...

    async def press_key(self, key: str) -> None: ...

    async def tap(self, x: int, y: int) -> None: ...


@dataclass(frozen=True)
class Step:
    """引数を確かめ終えた操作。key・position・milliseconds は名前に合うものだけ。"""

    name: str
    key: str | None = None
    position: ScreenPosition | None = None
    milliseconds: int | None = None


def prepare(
    name: str, arguments: Mapping[str, Any], key_names: Collection[str]
) -> Step:
    """操作の名前と引数を、同じ名前のツールと同じ決まりで確かめる。

    誤っていれば invalid_arguments。name は OPERATION_NAMES のどれか
    （そうでなければ呼ぶ側が先に断る）。
    """
    if name == TAKE_SCREENSHOT:
        parse_screenshot_arguments(arguments)
        return Step(name)
    if name == PRESS_KEY:
        return Step(name, key=parse_key_arguments(arguments, key_names))
    if name == TAP_SCREEN:
        return Step(name, position=parse_position_arguments(arguments))
    if name == WAIT:
        return Step(name, milliseconds=parse_wait_arguments(arguments))
    raise ValueError(name)


async def execute(step: Step, agent: OperationAgent) -> bytes | None:
    """qata-agent を呼ぶ操作を一つ実行する。take_screenshot は撮った PNG、ほかは None。

    wait は呼ばない（再生が待つ。docs/design/wait.md）。
    """
    if step.name == TAKE_SCREENSHOT:
        return await agent.get_screenshot()
    if step.name == PRESS_KEY and step.key is not None:
        await agent.press_key(step.key)
    elif step.name == TAP_SCREEN and step.position is not None:
        await agent.tap(step.position.x, step.position.y)
    else:
        raise ValueError(step.name)
    return None
