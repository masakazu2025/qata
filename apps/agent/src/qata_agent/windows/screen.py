"""仮想画面を PNG に撮る（ScreenPort の Windows の実装）。画面の形を読む。"""

from __future__ import annotations

import contextlib
import ctypes
import io
import logging
from collections.abc import Generator
from ctypes import wintypes
from typing import Any

from PIL import ImageGrab

from ..core.screen import Rect, ScreenShape

logger = logging.getLogger(__name__)

_SM_XVIRTUALSCREEN = 76
_SM_YVIRTUALSCREEN = 77
_SM_CXVIRTUALSCREEN = 78
_SM_CYVIRTUALSCREEN = 79
# Pillow の ImageGrab と同じ、モニターごとの拡大率を意識した状態
_PER_MONITOR_AWARE = -3

_MonitorProc = ctypes.WINFUNCTYPE(
    wintypes.BOOL,
    wintypes.HMONITOR,
    wintypes.HDC,
    ctypes.POINTER(wintypes.RECT),
    wintypes.LPARAM,
)


class WindowsScreen:
    def capture_png(self) -> bytes:
        # Pillow は Windows で撮る間だけモニターごとの拡大率を意識した状態にするので、
        # 拡大率が違うモニターがあっても実際の画素の大きさで撮れる
        image = ImageGrab.grab(all_screens=True)
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        return buffer.getvalue()


@contextlib.contextmanager
def per_monitor_dpi() -> Generator[None]:
    """この間だけ、このスレッドを拡大率で縮めない画素で扱う状態にする（撮る側と同じ基準）。"""
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
    user32.SetThreadDpiAwarenessContext.argtypes = [ctypes.c_void_p]
    try:
        old = user32.SetThreadDpiAwarenessContext(_PER_MONITOR_AWARE)
    except Exception:
        old = None
    if not old:
        logger.warning("拡大率を意識した状態にできなかった。位置がずれることがある")
    try:
        yield
    finally:
        if old:
            user32.SetThreadDpiAwarenessContext(old)


def read_shape() -> ScreenShape:
    """仮想画面とモニターの四角を、縮めない画素で読む。per_monitor_dpi の中で呼ぶ。"""
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.GetSystemMetrics.restype = ctypes.c_int
    user32.GetSystemMetrics.argtypes = [ctypes.c_int]
    left = user32.GetSystemMetrics(_SM_XVIRTUALSCREEN)
    top = user32.GetSystemMetrics(_SM_YVIRTUALSCREEN)
    width = user32.GetSystemMetrics(_SM_CXVIRTUALSCREEN)
    height = user32.GetSystemMetrics(_SM_CYVIRTUALSCREEN)
    monitors: list[Rect] = []

    def add(monitor: object, dc: object, rect: Any, data: object) -> bool:
        r = rect.contents
        monitors.append(Rect(r.left, r.top, r.right, r.bottom))
        return True

    user32.EnumDisplayMonitors.restype = wintypes.BOOL
    user32.EnumDisplayMonitors.argtypes = [
        wintypes.HDC,
        ctypes.c_void_p,
        _MonitorProc,
        wintypes.LPARAM,
    ]
    if not user32.EnumDisplayMonitors(None, None, _MonitorProc(add), 0):
        raise OSError(
            f"EnumDisplayMonitors が失敗した（エラー {ctypes.get_last_error()}）"
        )
    if width <= 0 or height <= 0 or not monitors:
        raise OSError(f"幅 {width}・高さ {height}・モニター {len(monitors)} 枚")
    return ScreenShape(Rect(left, top, left + width, top + height), tuple(monitors))
