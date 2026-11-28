"""スクリーンショットを撮る。"""

from __future__ import annotations

import io

from PIL import ImageGrab


class ScreenshotError(Exception):
    """画面を撮れなかった。"""


def capture_png() -> bytes:
    """全モニターを一枚に撮り、PNG のバイト列で返す。"""
    try:
        # Pillow は Windows で、撮る間だけモニターごとの DPI を意識した状態にするので、
        # 拡大率が違うモニターがあっても実際の画素の大きさで撮れる
        image = ImageGrab.grab(all_screens=True)
    except Exception as e:  # デスクトップのないセッションなどでは OSError になる
        raise ScreenshotError(f"画面を撮れなかった: {e}") from e
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()
