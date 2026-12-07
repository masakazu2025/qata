"""キーを押して離す。KeyboardPort の Windows の実装（SendInput）。

docs/os-boundary.md の SendInput。キーは仮想キーコードで送る。
"""

from __future__ import annotations

import ctypes
from collections.abc import Callable, Sequence
from ctypes import wintypes

_INPUT_KEYBOARD = 1
_KEYEVENTF_EXTENDEDKEY = 0x0001
_KEYEVENTF_KEYUP = 0x0002

# 名前 → 仮想キーコード（VK_ の値）
VK: dict[str, int] = {
    **{c: ord(c) for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"},
    **{f"F{n}": 0x6F + n for n in range(1, 25)},
    **{f"NUMPAD{n}": 0x60 + n for n in range(10)},
    "MULTIPLY": 0x6A,
    "ADD": 0x6B,
    "SUBTRACT": 0x6D,
    "DECIMAL": 0x6E,
    "DIVIDE": 0x6F,
    "RETURN": 0x0D,
    "ESCAPE": 0x1B,
    "TAB": 0x09,
    "SPACE": 0x20,
    "BACK": 0x08,
    "DELETE": 0x2E,
    "INSERT": 0x2D,
    "HOME": 0x24,
    "END": 0x23,
    "PRIOR": 0x21,
    "NEXT": 0x22,
    "LEFT": 0x25,
    "UP": 0x26,
    "RIGHT": 0x27,
    "DOWN": 0x28,
    "SHIFT": 0x10,
    "LSHIFT": 0xA0,
    "RSHIFT": 0xA1,
    "CONTROL": 0x11,
    "LCONTROL": 0xA2,
    "RCONTROL": 0xA3,
    "MENU": 0x12,
    "LMENU": 0xA4,
    "RMENU": 0xA5,
    "LWIN": 0x5B,
    "RWIN": 0x5C,
    "APPS": 0x5D,
    "CAPITAL": 0x14,
    "NUMLOCK": 0x90,
    "SCROLL": 0x91,
    "SNAPSHOT": 0x2C,
    "PAUSE": 0x13,
}

# 拡張キー。KEYEVENTF_EXTENDEDKEY を付けて送る
EXTENDED = frozenset(
    {
        *("INSERT", "DELETE", "HOME", "END", "PRIOR", "NEXT"),
        *("LEFT", "UP", "RIGHT", "DOWN", "RCONTROL", "RMENU"),
        *("LWIN", "RWIN", "APPS", "NUMLOCK", "DIVIDE", "SNAPSHOT"),
    }
)

# 送るキーの出来事（仮想キーコード, dwFlags）
KeyEvent = tuple[int, int]


def _event(key: str, up: bool) -> KeyEvent:
    flags = _KEYEVENTF_EXTENDEDKEY if key in EXTENDED else 0
    return (VK[key], flags | (_KEYEVENTF_KEYUP if up else 0))


def events_for(key: str) -> list[KeyEvent]:
    """キーの名前を、押す・離すの二つの出来事にする。"""
    return events_for_all([key])


def events_for_all(keys: Sequence[str]) -> list[KeyEvent]:
    """並びの順に押す出来事を並べ、続けて逆の順に離す出来事を並べる。"""
    return [_event(k, False) for k in keys] + [_event(k, True) for k in reversed(keys)]


class _KeybdInput(ctypes.Structure):
    _fields_ = (
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    )


class _MouseInput(ctypes.Structure):
    _fields_ = (
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    )


class _HardwareInput(ctypes.Structure):
    _fields_ = (
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    )


class _InputUnion(ctypes.Union):
    _fields_ = (("mi", _MouseInput), ("ki", _KeybdInput), ("hi", _HardwareInput))


class Input(ctypes.Structure):
    """INPUT 構造体。cbSize が実際の大きさと合わないと SendInput が 0 を返す。"""

    _anonymous_ = ("u",)
    _fields_ = (("type", wintypes.DWORD), ("u", _InputUnion))


def send_input(events: Sequence[KeyEvent]) -> int:
    """SendInput を一度呼ぶ。入った出来事の数を返す。"""
    inputs = (Input * len(events))()
    for slot, (vk, flags) in zip(inputs, events, strict=True):
        slot.type = _INPUT_KEYBOARD
        slot.ki = _KeybdInput(vk, 0, flags, 0, 0)
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(Input), ctypes.c_int]
    user32.SendInput.restype = wintypes.UINT
    return user32.SendInput(len(events), inputs, ctypes.sizeof(Input))


class WindowsKeyboard:
    def __init__(self, send: Callable[[Sequence[KeyEvent]], int] = send_input) -> None:
        self._send = send

    def press(self, key: str) -> None:
        self.press_all([key])

    def press_all(self, keys: Sequence[str]) -> None:
        """全部入らなければ OSError。途中まで入ったら、押したままを離して投げる。"""
        events = events_for_all(keys)
        inserted = self._send(events)
        if inserted == len(events):  # KEY-COMB-01, KEY-COMB-04
            return
        if inserted == 0:  # KEY-COMB-02, KEY-COMB-05
            raise OSError(
                f"SendInput が出来事を入れなかった（{ctypes.get_last_error()}）"
            )
        # KEY-COMB-03, KEY-COMB-06: 押したままにならないよう、離すを一度だけ送る
        count = len(keys)
        released = max(0, inserted - count)  # 離す出来事は、最後のキーから順に入る
        still_down = keys[: min(inserted, count - released)]
        self._send([_event(k, True) for k in reversed(still_down)])
        raise OSError(f"出来事が途中までしか入らなかった（{inserted}/{len(events)}）")
