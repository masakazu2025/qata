"""スクリーンショットを撮る。"""

from __future__ import annotations

import io
import logging

from PIL import ImageGrab

from .problem import AgentError, Code
from .session import ScreenState, screen_state

logger = logging.getLogger(__name__)

PREFIX = "画面を撮れなかった: "

# 撮れない状態ごとの detail。ロック中・ログオフ中で撮れなかったことが分かるようにする
REASONS: dict[ScreenState, str] = {
    ScreenState.LOCKED: (
        "画面がロックされている（ロック画面・サインイン画面などが出ている）"
    ),
    ScreenState.DISCONNECTED: (
        "このセッションが画面に出ていない"
        "（ユーザーの切り替えでサインイン画面が出ている、リモートデスクトップが切れているなど）"
    ),
    ScreenState.LOGGED_OFF: (
        "ログオフしている（このセッションにサインインしているユーザーがいない）"
    ),
}


class ScreenshotError(AgentError):
    """画面を撮れなかった。"""

    code = Code.SCREENSHOT_FAILED


def ensure_visible() -> None:
    """撮れない状態（ロック中・ログオフ中など）なら ScreenshotError にする。

    調べる処理が失敗したときは、ログに残して撮れる側に倒す（0001 と同じく撮ってみる）。
    """
    try:
        state = screen_state()
    except Exception:
        logger.warning("画面の状態を調べられなかったので、撮ってみる", exc_info=True)
        return
    if state is not ScreenState.AVAILABLE:
        raise ScreenshotError(PREFIX + REASONS[state])


def capture_png() -> bytes:
    """全モニターを一枚に撮り、PNG のバイト列で返す。

    ロック中・ログオフ中は、黒い画像を返さずに ScreenshotError にする。
    """
    ensure_visible()
    try:
        # Pillow は Windows で、撮る間だけモニターごとの DPI を意識した状態にするので、
        # 拡大率が違うモニターがあっても実際の画素の大きさで撮れる
        image = ImageGrab.grab(all_screens=True)
    except Exception as e:  # デスクトップのないセッションなどでは OSError になる
        ensure_visible()  # 撮る間にロックされたなら、その理由を返す
        raise ScreenshotError(f"{PREFIX}{e}") from e
    # 撮る間にロックされたなら、撮れた画像は黒いかもしれないので返さない
    ensure_visible()
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()
