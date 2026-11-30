"""中身（撮る処理・押す処理）を、待つ時間の上限を置いて回す。

Pillow の撮る処理や Windows の API は、途中で止める手段がない。
上限を過ぎても終わらない処理は、別のスレッドで回したまま待つのをやめる。
そういう処理が残っている間は、新しく始めずにすぐ返し、
返らない呼び出しが積み重ならないようにする。

docs/design/screenshot.md の SHOT-WAIT と SHOT-RANGE-02。理由は docs/adr/0007・0011。
"""

from __future__ import annotations

import asyncio
import contextlib
import contextvars
import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass

from .problem import AgentError

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Wording:
    """操作ごとのエラーの文とログの文。{timeout} には上限の秒数が入る。"""

    error: Callable[[str], AgentError]
    """エラーの文から、その操作の例外を作る。"""
    timed_out: str
    """上限を過ぎても終わらなかったときの文。"""
    still_running: str
    """上限を過ぎた処理が残っている間に呼ばれたときの文。"""
    late: str
    """上限を過ぎた処理が終わったときのログの主語（「上限を過ぎた撮る処理」など）。"""
    succeeded: str
    """上限を過ぎた処理が、例外でなく終わったときのログの文。"""
    thread: str
    """処理を回すスレッドの名前。"""


class _Job[T]:
    """一回の処理。状態は TimedRunner の lock の中で読み書きする。"""

    def __init__(self) -> None:
        self.result: list[T] = []
        self.error: BaseException | None = None
        self.finished = False
        self.abandoned = False

    def outcome(self) -> T:
        """終わった処理の結果を返す。例外で終わっていたら、それを投げ直す。"""
        if self.error is not None:
            raise self.error
        if not self.result:  # 終わった処理には結果か例外があるので、ここには来ない
            raise RuntimeError("処理が結果を返さなかった")
        return self.result[0]


def _notifier(
    loop: asyncio.AbstractEventLoop, done: asyncio.Event
) -> Callable[[], None]:
    """処理のスレッドから、待つ側の loop に終わりを知らせる関数を作る。"""

    def notify() -> None:
        # 待つ側の loop がもう閉じているときは、知らせる相手がいない
        with contextlib.suppress(RuntimeError):
            loop.call_soon_threadsafe(done.set)

    return notify


class TimedRunner:
    """処理を別のスレッドで回し、上限まで待つ。操作ごとに一つ作る。"""

    def __init__(self, wording: Wording, timeout: float) -> None:
        self._wording = wording
        self._timeout = timeout
        self._lock = threading.Lock()
        self._abandoned = 0

    @property
    def timeout(self) -> float:
        return self._timeout

    @property
    def abandoned(self) -> int:
        """上限を過ぎても終わっていない処理の数。"""
        with self._lock:
            return self._abandoned

    async def run[T](self, work: Callable[[], T]) -> T:
        self._refuse_while_abandoned()
        done = asyncio.Event()
        job: _Job[T] = _Job()
        notify = _notifier(asyncio.get_running_loop(), done)
        # 呼んだエンドポイントのログの文脈を、処理のスレッドにも引き継ぐ（LOG-CTX-02）
        context = contextvars.copy_context()
        threading.Thread(
            target=context.run,
            args=(self._work, work, job, notify),
            name=self._wording.thread,
            daemon=True,
        ).start()
        try:
            await asyncio.wait_for(done.wait(), self._timeout)
        except TimeoutError:
            self._abandon_unless_finished(job)
            # 上限を過ぎたちょうどそのときに終わっていたら、その結果を返す
        return job.outcome()

    def _message(self, template: str) -> str:
        return template.format(timeout=f"{self._timeout:g}")

    def _refuse_while_abandoned(self) -> None:
        with self._lock:
            if self._abandoned:  # SHOT-WAIT-02
                raise self._wording.error(self._message(self._wording.still_running))

    def _abandon_unless_finished[T](self, job: _Job[T]) -> None:
        with self._lock:
            if not job.finished:  # SHOT-WAIT-05・06
                job.abandoned = True
                self._abandoned += 1
                raise self._wording.error(
                    self._message(self._wording.timed_out)
                ) from None

    def _late_outcome(self, error: BaseException | None) -> str:
        # 例外の型と文だけを添える。要求の中身は処理に渡す決まった値だけなので、
        # 秘密は入らない（ERR-SECRET-02）
        if error is None:
            return self._wording.succeeded
        return f"例外で終わった: {type(error).__name__}: {error}"

    def _work[T](
        self, work: Callable[[], T], job: _Job[T], notify: Callable[[], None]
    ) -> None:
        """処理のスレッドで回す。"""
        try:
            job.result.append(work())
        except BaseException as e:  # 待つ側で投げ直す
            job.error = e
        finally:
            with self._lock:
                job.finished = True
                if job.abandoned:  # SHOT-WAIT-08
                    self._abandoned -= 1
                    logger.warning(
                        "%sが終わった（%s。結果は捨てた）。残っている処理は %d",
                        self._wording.late,
                        self._late_outcome(job.error),
                        self._abandoned,
                    )
            notify()
