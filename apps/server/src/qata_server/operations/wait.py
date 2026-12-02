"""手順の中の wait：決めた時間より短くは待たずに待つ。図や表は docs/design/wait.md。

時計は差し替えられる部品にする（テストで、本物の時間を待たずに確かめるため）。
"""

from __future__ import annotations

from typing import Protocol

import anyio


class Clock(Protocol):
    """単調に進む時計。now は秒、sleep は秒だけ眠る（早く起きることがある）。"""

    def now(self) -> float: ...

    async def sleep(self, seconds: float) -> None: ...


class MonotonicClock:
    """本物の時計（anyio の単調な時計）。"""

    def now(self) -> float:
        return anyio.current_time()

    async def sleep(self, seconds: float) -> None:
        await anyio.sleep(seconds)


async def wait_at_least(milliseconds: int, clock: Clock) -> None:
    """決めた時間より短くは待たない（WAIT-RUN-01）。

    眠りが早く起きたときは、足りない分を待ち直す。取り消されたら、待つのをやめる。
    """
    deadline = clock.now() + milliseconds / 1000
    while (left := deadline - clock.now()) > 0:
        await clock.sleep(left)
