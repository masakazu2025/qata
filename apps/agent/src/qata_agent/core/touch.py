"""タッチを送る部品の形。Windows の実装は windows/touch.py。"""

from __future__ import annotations

from typing import Protocol

from .screen import ScreenShape


class TouchPort(Protocol):
    """画面に触れて離す Windows の部品。機能のテストでは差し替える。"""

    def shape(self) -> ScreenShape:
        """画面の形を、呼ばれるたびに読む。読めなければ例外を投げる。"""
        ...

    def tap(self, point: tuple[int, int]) -> None:
        """Windows の座標の一点に触れて、すぐ離す。失敗なら離してから例外を投げる。"""
        ...
