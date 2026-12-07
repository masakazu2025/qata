"""画面の部品の形と、画像の位置から Windows の座標への直し。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from .problem import PositionOutOfScreenError


class ScreenPort(Protocol):
    """画面を撮る Windows の部品。機能のテストでは差し替える。"""

    def capture_png(self) -> bytes: ...


@dataclass(frozen=True)
class Rect:
    """Windows の座標の四角。right と bottom は含まない。"""

    left: int
    top: int
    right: int
    bottom: int

    def contains(self, x: int, y: int) -> bool:
        return self.left <= x < self.right and self.top <= y < self.bottom


@dataclass(frozen=True)
class ScreenShape:
    """呼ばれたときの画面。どれも拡大率で縮めない画素で読んだもの。"""

    bounds: Rect
    """仮想画面（全モニターを合わせた四角）。画像の (0, 0) はこの左上に当たる。"""
    monitors: tuple[Rect, ...]

    @property
    def width(self) -> int:
        return self.bounds.right - self.bounds.left

    @property
    def height(self) -> int:
        return self.bounds.bottom - self.bounds.top

    def to_windows(self, x: int, y: int) -> tuple[int, int]:
        """画像の位置を Windows の座標にする。画面の外なら PositionOutOfScreenError。

        文には受けた位置を入れず、受け付ける範囲だけを書く。
        """
        accepted = (
            f"受け付ける範囲は 0 ≤ x < {self.width}、0 ≤ y < {self.height}"
            "（画像の幅と高さ）"
        )
        if x >= self.width or y >= self.height:  # TAP-POS-02, TAP-POS-03
            raise PositionOutOfScreenError(f"位置が画面の外: {accepted}")
        point = (self.bounds.left + x, self.bounds.top + y)  # TAP-POS-01
        if not any(m.contains(*point) for m in self.monitors):  # TAP-POS-04
            raise PositionOutOfScreenError(
                f"位置が画面の外: その位置にモニターがない。{accepted}"
            )
        return point
