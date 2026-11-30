"""撮る処理を、待つ時間の上限を置いて回す。

撮る処理（Pillow の ImageGrab.grab など）は途中で止める口がない。
上限を過ぎても終わらない撮る処理は、別のスレッドで回したまま待つのをやめる。
そういう撮る処理が残っている間は、新しく撮り始めずにすぐ返し、
返らない呼び出しが積み重ならないようにする。

docs/design/screenshot.md の SHOT-WAIT と SHOT-RANGE-02。
"""

from __future__ import annotations

import asyncio
import contextlib
import contextvars
import logging
import threading
from collections.abc import Callable

from .screenshot import PREFIX, ScreenshotError

logger = logging.getLogger(__name__)

# qata-server が qata-agent を待つ時間（15 秒）より短くする
CAPTURE_TIMEOUT = 10.0


class _Job:
    """一回の撮る処理。状態は CaptureRunner の lock の中で読み書きする。"""

    def __init__(self) -> None:
        self.result: bytes | None = None
        self.error: BaseException | None = None
        self.finished = False
        self.abandoned = False

    def outcome(self) -> bytes:
        """終わった撮る処理の結果を返す。例外で終わっていたら、それを投げ直す。"""
        if self.error is not None:
            raise self.error
        if self.result is None:  # 撮る処理は bytes を返すので、ここには来ない
            raise RuntimeError("撮る処理が結果を返さなかった")
        return self.result


def _notifier(
    loop: asyncio.AbstractEventLoop, done: asyncio.Event
) -> Callable[[], None]:
    """撮る処理のスレッドから、待つ側の loop に終わりを知らせる関数を作る。"""

    def notify() -> None:
        # 待つ側の loop がもう閉じているときは、知らせる相手がいない
        with contextlib.suppress(RuntimeError):
            loop.call_soon_threadsafe(done.set)

    return notify


def _late_outcome(error: BaseException | None) -> str:
    # 例外の型と文だけを添える。要求の中身は撮る処理に渡らないので、
    # 秘密は入らない（ERR-SECRET-02）
    if error is None:
        return "画像が撮れた"
    return f"例外で終わった: {type(error).__name__}: {error}"


class CaptureRunner:
    """撮る処理を別のスレッドで回し、上限まで待つ。"""

    def __init__(
        self, capture: Callable[[], bytes], timeout: float = CAPTURE_TIMEOUT
    ) -> None:
        self._capture = capture
        self._timeout = timeout
        self._lock = threading.Lock()
        self._abandoned = 0

    @property
    def timeout(self) -> float:
        return self._timeout

    @property
    def abandoned(self) -> int:
        """上限を過ぎても終わっていない撮る処理の数。"""
        with self._lock:
            return self._abandoned

    async def run(self) -> bytes:
        self._refuse_while_abandoned()
        done = asyncio.Event()
        job = _Job()
        notify = _notifier(asyncio.get_running_loop(), done)
        # 呼んだ口のログの文脈を、撮る処理のスレッドにも引き継ぐ（LOG-CTX-02）
        context = contextvars.copy_context()
        threading.Thread(
            target=context.run,
            args=(self._work, job, notify),
            name="qata-capture",
            daemon=True,
        ).start()
        try:
            await asyncio.wait_for(done.wait(), self._timeout)
        except TimeoutError:
            self._abandon_unless_finished(job)
            # 上限を過ぎたちょうどそのときに終わっていたら、その結果を返す
        return job.outcome()

    def _refuse_while_abandoned(self) -> None:
        with self._lock:
            if self._abandoned:  # SHOT-WAIT-02
                raise ScreenshotError(
                    f"{PREFIX}前に撮り始めた処理が、{self._timeout:g} 秒を過ぎても"
                    "まだ終わっていない"
                )

    def _abandon_unless_finished(self, job: _Job) -> None:
        with self._lock:
            if not job.finished:  # SHOT-WAIT-05・06
                job.abandoned = True
                self._abandoned += 1
                raise ScreenshotError(
                    f"{PREFIX}撮る処理が {self._timeout:g} 秒のうちに終わらなかった"
                ) from None

    def _work(self, job: _Job, notify: Callable[[], None]) -> None:
        """撮る処理のスレッドで回す。"""
        try:
            job.result = self._capture()
        except BaseException as e:  # 待つ側で投げ直す
            job.error = e
        finally:
            with self._lock:
                job.finished = True
                if job.abandoned:  # SHOT-WAIT-08
                    self._abandoned -= 1
                    logger.warning(
                        "上限を過ぎた撮る処理が終わった（%s。結果は捨てた）。"
                        "残っている撮る処理は %d",
                        _late_outcome(job.error),
                        self._abandoned,
                    )
            notify()
