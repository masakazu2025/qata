"""SendInput を差し替えて、送る出来事と戻り値ごとの扱いを確かめるもの。"""

import ctypes
import sys
from collections.abc import Sequence

import pytest

from qata_agent.core.keys import KEY_NAMES
from qata_agent.windows.keyboard import (
    EXTENDED,
    VK,
    KeyEvent,
    WindowsKeyboard,
    events_for,
)

KEYUP = 0x0002
EXTENDEDKEY = 0x0001


class FakeSend:
    """呼ばれた出来事を残し、決めた数を返す。"""

    def __init__(self, *returns: int) -> None:
        self.returns = list(returns)
        self.calls: list[list[KeyEvent]] = []

    def __call__(self, events: Sequence[KeyEvent]) -> int:
        self.calls.append(list(events))
        return self.returns.pop(0)


def test_仮想キーコードの表と契約の一覧は同じ名前を持つ() -> None:
    assert set(VK) == set(KEY_NAMES)
    assert set(KEY_NAMES) >= EXTENDED


def test_KEY_MAP_02_拡張でないキーは仮想キーコードだけで押すと離すを送る() -> None:
    """KEY-MAP-02"""
    assert events_for("A") == [(0x41, 0), (0x41, KEYUP)]


def test_KEY_MAP_01_拡張キーは拡張のフラグを付けて押すと離すを送る() -> None:
    """KEY-MAP-01"""
    assert events_for("LEFT") == [
        (0x25, EXTENDEDKEY),
        (0x25, EXTENDEDKEY | KEYUP),
    ]


def test_KEY_COMB_01_二つ入ったら一度の呼び出しで送って何も投げない() -> None:
    """KEY-COMB-01"""
    send = FakeSend(2)
    WindowsKeyboard(send).press("A")
    assert send.calls == [events_for("A")]


def test_KEY_COMB_02_一つも入らなかったら送り直さずにOSErrorを投げる() -> None:
    """KEY-COMB-02。送り直しを足すと落ちる"""
    send = FakeSend(0)
    with pytest.raises(OSError, match="SendInput"):
        WindowsKeyboard(send).press("A")
    assert len(send.calls) == 1


def test_KEY_COMB_03_押すだけ入ったら離すを一度だけ送り直してOSErrorを投げる() -> None:
    """KEY-COMB-03、KEY-SEQ-03。送り直しを外すと落ちる"""
    send = FakeSend(1, 1)
    with pytest.raises(OSError, match="押すだけ"):
        WindowsKeyboard(send).press("A")
    assert send.calls == [events_for("A"), [(0x41, KEYUP)]]


@pytest.mark.skipif(sys.platform != "win32", reason="Windows だけ")
def test_INPUT構造体の大きさはWindowsが求める値と合う() -> None:
    """os-boundary: SendInput 戻り値 0（INPUT の大きさの誤り）"""
    from qata_agent.windows.keyboard import Input

    expected = 40 if ctypes.sizeof(ctypes.c_void_p) == 8 else 28
    assert ctypes.sizeof(Input) == expected
