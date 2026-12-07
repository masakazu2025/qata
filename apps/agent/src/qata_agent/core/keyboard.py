"""キーを送る部品の形。Windows の実装は windows/keyboard.py。"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol


class KeyboardPort(Protocol):
    """キーを押して離す Windows の部品。機能のテストでは差し替える。"""

    def press(self, key: str) -> None:
        """キーの名前（KEY_NAMES のどれか）を、押して離す。送れなければ例外を投げる。"""
        ...

    def press_all(self, keys: Sequence[str]) -> None:
        """並びの順に全部押し、逆の順に離す。送れなければ、押したままのキーを離してから例外を投げる。"""
        ...
