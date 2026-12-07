"""一点に触れて離す。TouchPort の Windows の実装（InjectTouchInput）。

docs/design/tap.md。跡を出さない形（TOUCH_FEEDBACK_NONE）・指 1 本で送る。
"""

from __future__ import annotations

import ctypes
import logging
from collections.abc import Callable
from ctypes import wintypes

from ..core.screen import ScreenShape
from .screen import per_monitor_dpi, read_shape

logger = logging.getLogger(__name__)

Point = tuple[int, int]
# 送る入力の印。受け付けたかと、エラーの番号を返す
Send = Callable[[Point, int], tuple[bool, int]]

# 触れる入力（DOWN・INRANGE・INCONTACT）と、離す入力（UP）の印
DOWN = 0x00010000 | 0x00000002 | 0x00000004
UP = 0x00040000

_PT_TOUCH = 2
_TOUCH_FEEDBACK_NONE = 3
_MAX_CONTACTS = 1


class _PointerInfo(ctypes.Structure):
    _fields_ = (
        ("pointerType", wintypes.DWORD),
        ("pointerId", ctypes.c_uint32),
        ("frameId", ctypes.c_uint32),
        ("pointerFlags", ctypes.c_uint32),
        ("sourceDevice", wintypes.HANDLE),
        ("hwndTarget", wintypes.HWND),
        ("ptPixelLocation", wintypes.POINT),
        ("ptHimetricLocation", wintypes.POINT),
        ("ptPixelLocationRaw", wintypes.POINT),
        ("ptHimetricLocationRaw", wintypes.POINT),
        ("dwTime", wintypes.DWORD),
        ("historyCount", ctypes.c_uint32),
        ("InputData", ctypes.c_int32),
        ("dwKeyStates", wintypes.DWORD),
        ("PerformanceCount", ctypes.c_uint64),
        ("ButtonChangeType", ctypes.c_int),
    )


class _PointerTouchInfo(ctypes.Structure):
    _fields_ = (
        ("pointerInfo", _PointerInfo),
        ("touchFlags", ctypes.c_uint32),
        ("touchMask", ctypes.c_uint32),
        ("rcContact", wintypes.RECT),
        ("rcContactRaw", wintypes.RECT),
        ("orientation", ctypes.c_uint32),
        ("pressure", ctypes.c_uint32),
    )


def initialize() -> tuple[bool, int]:
    """タッチの入力を、指 1 本・跡を出さない形で使えるようにする。"""
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.InitializeTouchInjection.restype = wintypes.BOOL
    user32.InitializeTouchInjection.argtypes = [ctypes.c_uint32, wintypes.DWORD]
    ctypes.set_last_error(0)
    ok = bool(user32.InitializeTouchInjection(_MAX_CONTACTS, _TOUCH_FEEDBACK_NONE))
    return ok, ctypes.get_last_error()


def send_touch(point: Point, flags: int) -> tuple[bool, int]:
    """指 1 本のタッチの入力を一つ送る。受け付けたかと、エラーの番号を返す。"""
    info = _PointerTouchInfo()
    info.pointerInfo.pointerType = _PT_TOUCH
    info.pointerInfo.pointerId = 0
    info.pointerInfo.pointerFlags = flags
    info.pointerInfo.ptPixelLocation = wintypes.POINT(*point)
    # touchMask は 0（触れる範囲などは送らない）
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.InjectTouchInput.restype = wintypes.BOOL
    user32.InjectTouchInput.argtypes = [
        ctypes.c_uint32,
        ctypes.POINTER(_PointerTouchInfo),
    ]
    ctypes.set_last_error(0)
    ok = bool(user32.InjectTouchInput(1, ctypes.byref(info)))
    return ok, ctypes.get_last_error()


class WindowsTouch:
    def __init__(
        self,
        init: Callable[[], tuple[bool, int]] = initialize,
        send: Send = send_touch,
    ) -> None:
        self._init = init
        self._send = send

    def shape(self) -> ScreenShape:
        with per_monitor_dpi():
            return read_shape()

    def tap(self, point: Point) -> None:
        """触れて、すぐ離す。失敗したら OSError（触れたあとなら離し直してから）。"""
        with per_monitor_dpi():
            self._tap(point)

    def _tap(self, point: Point) -> None:
        ok, error = self._init()
        if not ok:  # TAP-SEQ-02
            raise _rejected("初期化", error)
        ok, error = self._send(point, DOWN)
        if not ok:  # TAP-SEQ-02：触れていないので、離さない
            raise _rejected("触れる入力", error)
        try:
            ok, error = self._send(point, UP)
        except Exception:  # TAP-SEQ-03
            self._release(point)
            raise
        if not ok:  # TAP-SEQ-03：触れたままにしないよう、離し直してから返す
            self._release(point)
            raise _rejected("離す入力", error)

    def _release(self, point: Point) -> None:
        """離す入力を一度だけ送り直す。入らなければ、触れたままのことを警告に残す。"""
        try:
            ok, _ = self._send(point, UP)
        except Exception:
            ok = False
        if not ok:
            logger.warning(
                "離す入力も Windows が受け付けなかった。画面に触れたままのことがある"
            )


def _rejected(what: str, error: int) -> OSError:
    return OSError(
        f"Windows がタッチの入力を受け付けなかった（{what}。エラー {error}）"
    )
