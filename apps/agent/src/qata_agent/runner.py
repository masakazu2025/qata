"""撮る処理を、待つ時間の上限を置いて回す。

撮る処理（Pillow の ImageGrab.grab など）は途中で止める口がない。
上限を過ぎても終わらない撮る処理は、別のスレッドで回したまま待つのをやめる。
そういう撮る処理が残っている間は、新しく撮り始めずにすぐ返し、
返らない呼び出しが積み重ならないようにする。

docs/design/screenshot.md の SHOT-WAIT と SHOT-RANGE-02。
"""

from __future__ import annotations

import asyncio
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
        with self._lock:
            if self._abandoned:  # SHOT-WAIT-02
                raise ScreenshotError(
                    f"{PREFIX}前に撮り始めた処理が、{self._timeout:g} 秒を過ぎても"
                    "まだ終わっていない"
                )
        loop = asyncio.get_running_loop()
        done = asyncio.Event()
        job = _Job()

        def notify() -> None:
            try:
                loop.call_soon_threadsafe(done.set)
            except RuntimeError:  # 待つ側の loop がもう閉じている
                pass

        def work() -> None:
            try:
                job.result = self._capture()
            except BaseException as e:  # 待つ側で投げ直す
                job.error = e
            finally:
                with self._lock:
                    job.finished = True
                    if job.abandoned:  # SHOT-WAIT-08
                        self._abandoned -= 1
                        # 例外の型と文だけを添える。要求の中身は撮る処理に渡らないので、
                        # 秘密は入らない（ERR-SECRET-02）
                        error = job.error
                        outcome = (
                            "画像が撮れた"
                            if error is None
                            else f"例外で終わった: {type(error).__name__}: {error}"
                        )
                        logger.warning(
                            "上限を過ぎた撮る処理が終わった（%s。結果は捨てた）。"
                            "残っている撮る処理は %d",
                            outcome,
                            self._abandoned,
                        )
                notify()

        threading.Thread(target=work, name="qata-capture", daemon=True).start()
        try:
            await asyncio.wait_for(done.wait(), self._timeout)
        except TimeoutError:
            with self._lock:
                if not job.finished:  # SHOT-WAIT-05・06
                    job.abandoned = True
                    self._abandoned += 1
                    raise ScreenshotError(
                        f"{PREFIX}撮る処理が {self._timeout:g} 秒のうちに終わらなかった"
                    ) from None
            # 上限を過ぎたちょうどそのときに終わっていたら、その結果を返す
        if job.error is not None:
            raise job.error
        assert job.result is not None
        return job.result
