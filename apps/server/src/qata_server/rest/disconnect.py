"""呼んだ側の接続が切れたら、処理を取り消す。

図や表は docs/design/playback.md の PLAY-STOP-13〜15。理由は docs/adr/0020。
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable

import anyio
from starlette.types import Receive


async def run_while_connected[T](
    receive: Receive, work: Callable[[], Awaitable[T]]
) -> T | None:
    """work() を実行する。終わる前に接続が切れたら、取り消して None を返す。

    本文を読み終えた後に呼ぶ（receive に残るのは、切れた知らせだけ）。
    work() の例外は、そのまま投げる。
    """
    cancel_scope = anyio.CancelScope()
    result: T | None = None
    error: Exception | None = None

    async def watch() -> None:
        while (await receive())["type"] != "http.disconnect":
            pass
        cancel_scope.cancel()

    async with anyio.create_task_group() as tasks:
        tasks.start_soon(watch)
        with cancel_scope:
            try:
                result = await work()
            # タスクグループの中で投げると ExceptionGroup に包まれるので、外で投げ直す
            except Exception as exc:
                error = exc
        tasks.cancel_scope.cancel()
    if error is not None:
        raise error
    return result
