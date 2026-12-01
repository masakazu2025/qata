"""画面の位置を一つタップする。docs/design/tap.md（TAP-COMB・TAP-SEND）。

送り方の理由は docs/adr/0014-touch-injection.md。
"""

from __future__ import annotations

import ctypes
import logging
import sys
from collections.abc import Callable

from ..runner import Wording
from .input import InputError, ensure_deliverable
from .screen import Screen

logger = logging.getLogger(__name__)

PREFIX = "タップできなかった: "

# 触れる入力（DOWN・INRANGE・INCONTACT）と、離す入力（UP）の印（TAP-SEND-01）
DOWN = 0x00010000 | 0x00000002 | 0x00000004
UP = 0x00040000

# タップする処理を上限まで待つときの文（TAP-WAIT）
WORDING = Wording(
    error=InputError,
    timed_out=PREFIX
    + "タップする処理が {timeout} 秒のうちに終わらなかった"
    + "（あとでタップされることがある）",
    still_running=PREFIX
    + "前にタップし始めた処理が、{timeout} 秒を過ぎてもまだ終わっていない",
    late="上限を過ぎたタップする処理",
    succeeded="タップした",
    thread="qata-touch",
)

Point = tuple[int, int]


def tap(x: int, y: int) -> None:
    """画像の位置 (x, y) を一つタップする。x・y は 0 以上の整数だけ。"""
    ensure_deliverable(PREFIX)  # TAP-COMB-01・03
    if sys.platform != "win32":  # TAP-COMB-09
        raise InputError(PREFIX + "Windows でないので、タッチの入力を送れない")
    with per_monitor_dpi():
        point = _read_screen().to_windows(x, y)  # TAP-COMB-04
        _touch(point)


def _read_screen() -> Screen:
    try:
        return read_screen()
    except Exception as e:  # TAP-POS-07
        raise InputError(
            f"{PREFIX}画面の大きさを読めなかった（{type(e).__name__}: {e}）"
        ) from e


def _rejected(what: str, error: int) -> InputError:
    return InputError(
        f"{PREFIX}Windows がタッチの入力を受け付けなかった（{what}。エラー {error}）"
    )


def _touch(point: Point) -> None:
    """初期化して、触れる入力と離す入力を続けて送る（TAP-SEND・TAP-RANGE-03）。"""
    ok, error = initialize()
    if not ok:  # TAP-COMB-05
        raise _rejected("タッチの入力を使えない", error)
    ok, error = send_touch(point, DOWN)
    if not ok:  # TAP-COMB-06
        raise _rejected("触れる入力", error)
    try:
        ok, error = send_touch(point, UP)
    except InputError:  # TAP-COMB-11：触れたままにしないよう、離し直してから返す
        _release(point)
        raise
    if ok:  # TAP-COMB-02
        return
    _release(point)  # TAP-COMB-07・08
    raise _rejected("離す入力", error)


def _release(point: Point) -> None:
    try:
        ok, _ = send_touch(point, UP)
    except InputError:  # 離し直しの失敗は、タップできなかったことに含める
        ok = False
    if not ok:  # TAP-COMB-08
        logger.warning(
            "離す入力も Windows が受け付けなかった。画面に触れたままのことがある"
        )


def _call(work: Callable[[], tuple[bool, int]]) -> tuple[bool, int]:
    try:
        return work()
    except Exception as e:  # TAP-COMB-10：ctypes の引数の誤り・OSError など
        # 渡すのは決まった値と座標だけなので、例外の文に秘密は入らない
        raise InputError(
            f"{PREFIX}タッチの入力を送る呼び出しが失敗した（{type(e).__name__}: {e}）"
        ) from e


def initialize() -> tuple[bool, int]:
    """タッチの入力を、指 1 本・跡を出さない形で使えるようにする（TAP-SEND-02）。"""
    return _call(_initialize_windows)


def send_touch(point: Point, flags: int) -> tuple[bool, int]:
    """指 1 本のタッチの入力を一つ送る。受け付けたかと、エラーの番号を返す。"""
    return _call(lambda: _send_windows(point, flags))


if sys.platform == "win32":
    from ctypes import wintypes

    from .screen import per_monitor_dpi, read_screen

    _PT_TOUCH = 2
    _TOUCH_FEEDBACK_NONE = 3
    _MAX_CONTACTS = 1

    # 構造体の名前は、Windows の POINTER_INFO・POINTER_TOUCH_INFO
    class _PointerInfo(ctypes.Structure):
        _fields_ = [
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
        ]

    class _PointerTouchInfo(ctypes.Structure):
        _fields_ = [
            ("pointerInfo", _PointerInfo),
            ("touchFlags", ctypes.c_uint32),
            ("touchMask", ctypes.c_uint32),
            ("rcContact", wintypes.RECT),
            ("rcContactRaw", wintypes.RECT),
            ("orientation", ctypes.c_uint32),
            ("pressure", ctypes.c_uint32),
        ]

    _user32 = ctypes.WinDLL("user32", use_last_error=True)
    _initialize = _user32.InitializeTouchInjection
    _initialize.restype = wintypes.BOOL
    _initialize.argtypes = [ctypes.c_uint32, wintypes.DWORD]
    _inject = _user32.InjectTouchInput
    _inject.restype = wintypes.BOOL
    _inject.argtypes = [ctypes.c_uint32, ctypes.POINTER(_PointerTouchInfo)]

    def _touch_info(point: Point, flags: int) -> _PointerTouchInfo:
        info = _PointerTouchInfo()
        info.pointerInfo.pointerType = _PT_TOUCH
        info.pointerInfo.pointerId = 0
        info.pointerInfo.pointerFlags = flags
        info.pointerInfo.ptPixelLocation = wintypes.POINT(*point)
        # touchMask は 0（TOUCH_MASK_NONE）。触れる範囲は送らない（TAP-RANGE-04）
        return info

    def _initialize_windows() -> tuple[bool, int]:
        ctypes.set_last_error(0)
        ok = bool(_initialize(_MAX_CONTACTS, _TOUCH_FEEDBACK_NONE))
        return ok, ctypes.get_last_error()

    def _send_windows(point: Point, flags: int) -> tuple[bool, int]:
        info = _touch_info(point, flags)
        ctypes.set_last_error(0)
        ok = bool(_inject(1, ctypes.byref(info)))
        return ok, ctypes.get_last_error()
