"""画面を扱う部品の形。Windows の実装は windows/screen.py。"""

from __future__ import annotations

from typing import Protocol


class ScreenPort(Protocol):
    """画面を撮る Windows の部品。機能のテストでは差し替える。"""

    def capture_png(self) -> bytes: ...
