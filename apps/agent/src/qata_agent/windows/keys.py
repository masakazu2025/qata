"""キーの名前から、Windows に送るスキャンコードへの変換表。

名前は契約の contracts/schemas/key-name.schema.json（KeyboardEvent.code の値）。
受け付ける名前の一覧は、この表のキーにする。表のキーが契約の enum と同じ組かは、
テスト（tests/windows/test_keys.py）が契約を読んで確かめる（docs/adr/0013）。
送り方は docs/design/key-press.md の KEY-SEND。
"""

from __future__ import annotations

from typing import NamedTuple


class ScanCode(NamedTuple):
    code: int
    """スキャンコード（セット 1）。"""
    extended: bool = False
    """E0 の付くキー。拡張キーの印を付けて送る。"""


# fmt: off
# KEY-SEND-01〜03・04・05・07：拡張の印なし
_PLAIN: dict[str, int] = {
    "KeyA": 0x1E, "KeyB": 0x30, "KeyC": 0x2E, "KeyD": 0x20, "KeyE": 0x12, "KeyF": 0x21,
    "KeyG": 0x22, "KeyH": 0x23, "KeyI": 0x17, "KeyJ": 0x24, "KeyK": 0x25, "KeyL": 0x26,
    "KeyM": 0x32, "KeyN": 0x31, "KeyO": 0x18, "KeyP": 0x19, "KeyQ": 0x10, "KeyR": 0x13,
    "KeyS": 0x1F, "KeyT": 0x14, "KeyU": 0x16, "KeyV": 0x2F, "KeyW": 0x11, "KeyX": 0x2D,
    "KeyY": 0x15, "KeyZ": 0x2C,
    "Digit1": 0x02, "Digit2": 0x03, "Digit3": 0x04, "Digit4": 0x05, "Digit5": 0x06,
    "Digit6": 0x07, "Digit7": 0x08, "Digit8": 0x09, "Digit9": 0x0A, "Digit0": 0x0B,
    "F1": 0x3B, "F2": 0x3C, "F3": 0x3D, "F4": 0x3E, "F5": 0x3F, "F6": 0x40,
    "F7": 0x41, "F8": 0x42, "F9": 0x43, "F10": 0x44, "F11": 0x57, "F12": 0x58,
    "F13": 0x64, "F14": 0x65, "F15": 0x66, "F16": 0x67, "F17": 0x68, "F18": 0x69,
    "F19": 0x6A, "F20": 0x6B, "F21": 0x6C, "F22": 0x6D, "F23": 0x6E, "F24": 0x76,
    "Numpad7": 0x47, "Numpad8": 0x48, "Numpad9": 0x49, "Numpad4": 0x4B, "Numpad5": 0x4C,
    "Numpad6": 0x4D, "Numpad1": 0x4F, "Numpad2": 0x50, "Numpad3": 0x51, "Numpad0": 0x52,
    "NumpadDecimal": 0x53, "NumpadAdd": 0x4E, "NumpadSubtract": 0x4A,
    "NumpadMultiply": 0x37,
    "Enter": 0x1C, "Tab": 0x0F, "Space": 0x39, "Backspace": 0x0E, "Escape": 0x01,
}

# KEY-SEND-06・08：E0 の付くキー。拡張の印を付ける
_EXTENDED: dict[str, int] = {
    "NumpadEnter": 0x1C, "NumpadDivide": 0x35,
    "Insert": 0x52, "Delete": 0x53, "Home": 0x47, "End": 0x4F,
    "PageUp": 0x49, "PageDown": 0x51,
    "ArrowUp": 0x48, "ArrowDown": 0x50, "ArrowLeft": 0x4B, "ArrowRight": 0x4D,
}
# fmt: on

SCAN_CODES: dict[str, ScanCode] = {
    **{name: ScanCode(code) for name, code in _PLAIN.items()},
    **{name: ScanCode(code, extended=True) for name, code in _EXTENDED.items()},
}
"""名前ごとの送る値。キーの組が、受け付ける名前の一覧（KEY-RANGE-01）。"""
