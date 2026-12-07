"""仮想画面を PNG に撮る。ScreenPort の Windows の実装。"""

from __future__ import annotations

import io

from PIL import ImageGrab


class WindowsScreen:
    def capture_png(self) -> bytes:
        # Pillow は Windows で撮る間だけモニターごとの拡大率を意識した状態にするので、
        # 拡大率が違うモニターがあっても実際の画素の大きさで撮れる
        image = ImageGrab.grab(all_screens=True)
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        return buffer.getvalue()
