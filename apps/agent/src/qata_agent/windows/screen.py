"""画面の形（仮想画面とモニターの四角）と、画像の位置から Windows の座標への直し。

docs/design/tap.md の TAP-POS。画像の (0, 0) は仮想画面の左上に当たる。
"""

from __future__ import annotations

import contextlib
import ctypes
import logging
import sys
from collections.abc import Generator
from dataclasses import dataclass
from typing import Any

from ..problem import AgentError, Code

logger = logging.getLogger(__name__)


class PositionOutOfScreenError(AgentError):
    """位置が、呼ばれたときの画面の外。"""

    code = Code.POSITION_OUT_OF_SCREEN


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
class Screen:
    """呼ばれたときの画面。どれも拡大率で縮めない画素で読んだもの。"""

    bounds: Rect
    """仮想画面（全モニターを合わせた四角）。"""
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
        if x >= self.width or y >= self.height:  # TAP-POS-02・03
            raise PositionOutOfScreenError(f"位置が画面の外: {accepted}")
        # TAP-POS-01・05・06
        point = (self.bounds.left + x, self.bounds.top + y)
        if not any(m.contains(*point) for m in self.monitors):  # TAP-POS-04
            raise PositionOutOfScreenError(
                f"位置が画面の外: その位置にモニターがない。{accepted}"
            )
        return point


if sys.platform == "win32":
    from ctypes import wintypes

    _SM_XVIRTUALSCREEN = 76
    _SM_YVIRTUALSCREEN = 77
    _SM_CXVIRTUALSCREEN = 78
    _SM_CYVIRTUALSCREEN = 79
    # Pillow の ImageGrab と同じ、モニターごとの拡大率を意識した状態
    _PER_MONITOR_AWARE = -3

    _user32 = ctypes.WinDLL("user32", use_last_error=True)
    _get_metrics = _user32.GetSystemMetrics
    _get_metrics.restype = ctypes.c_int
    _get_metrics.argtypes = [ctypes.c_int]
    _set_dpi_context = _user32.SetThreadDpiAwarenessContext
    _set_dpi_context.restype = ctypes.c_void_p
    _set_dpi_context.argtypes = [ctypes.c_void_p]
    _MonitorProc = ctypes.WINFUNCTYPE(
        wintypes.BOOL,
        wintypes.HMONITOR,
        wintypes.HDC,
        ctypes.POINTER(wintypes.RECT),
        wintypes.LPARAM,
    )
    _enum_monitors = _user32.EnumDisplayMonitors
    _enum_monitors.restype = wintypes.BOOL
    _enum_monitors.argtypes = [
        wintypes.HDC,
        ctypes.c_void_p,
        _MonitorProc,
        wintypes.LPARAM,
    ]

    @contextlib.contextmanager
    def per_monitor_dpi() -> Generator[None]:
        """この間だけ、このスレッドを拡大率で縮めない画素で扱う状態にする。"""
        try:
            old = _set_dpi_context(_PER_MONITOR_AWARE)
        except Exception:  # TAP-POS-08：失敗を返したときと同じに扱う
            old = None
        if not old:  # TAP-POS-08
            logger.warning("拡大率を意識した状態にできなかった。位置がずれることがある")
        try:
            yield
        finally:
            if old:
                _set_dpi_context(old)

    def read_screen() -> Screen:
        """仮想画面とモニターの四角を読む。per_monitor_dpi の中で呼ぶ。"""
        left = _get_metrics(_SM_XVIRTUALSCREEN)
        top = _get_metrics(_SM_YVIRTUALSCREEN)
        width = _get_metrics(_SM_CXVIRTUALSCREEN)
        height = _get_metrics(_SM_CYVIRTUALSCREEN)
        monitors: list[Rect] = []

        def add(monitor: object, dc: object, rect: Any, data: object) -> bool:
            r = rect.contents
            monitors.append(Rect(r.left, r.top, r.right, r.bottom))
            return True

        if not _enum_monitors(None, None, _MonitorProc(add), 0):
            raise OSError(
                f"EnumDisplayMonitors が失敗した（エラー {ctypes.get_last_error()}）"
            )
        if width <= 0 or height <= 0 or not monitors:  # TAP-POS-07
            raise OSError(f"幅 {width}・高さ {height}・モニター {len(monitors)} 枚")
        return Screen(Rect(left, top, left + width, top + height), tuple(monitors))
