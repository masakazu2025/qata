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
    events_for_all,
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
    with pytest.raises(OSError, match="途中まで"):
        WindowsKeyboard(send).press("A")
    assert send.calls == [events_for("A"), [(0x41, KEYUP)]]


def test_KEY_MAP_03_並びの順に押し逆の順に離し拡張キーには各自印を付ける() -> None:
    """KEY-MAP-03、KEY-MAP-01、KEY-MAP-02"""
    assert events_for_all(["CONTROL", "LEFT", "A"]) == [
        (0x11, 0),
        (0x25, EXTENDEDKEY),
        (0x41, 0),
        (0x41, KEYUP),
        (0x25, EXTENDEDKEY | KEYUP),
        (0x11, KEYUP),
    ]


def test_KEY_COMB_04_全部入ったら一度の呼び出しで送って何も投げない() -> None:
    """KEY-COMB-04"""
    send = FakeSend(4)
    WindowsKeyboard(send).press_all(["CONTROL", "A"])
    assert send.calls == [events_for_all(["CONTROL", "A"])]


def test_KEY_COMB_05_一つも入らなかったら送り直さずにOSErrorを投げる() -> None:
    """KEY-COMB-05。送り直しを足すと落ちる"""
    send = FakeSend(0)
    with pytest.raises(OSError, match="SendInput"):
        WindowsKeyboard(send).press_all(["CONTROL", "A"])
    assert len(send.calls) == 1


@pytest.mark.parametrize(
    ("inserted", "released"),
    [
        (1, [(0x11, KEYUP)]),
        (2, [(0x41, KEYUP), (0x11, KEYUP)]),
        (3, [(0x11, KEYUP)]),
    ],
    ids=["CONTROLだけ押した", "二つ押して離すが入らない", "Aだけ離した"],
)
def test_KEY_COMB_06_途中まで入ったら押したままのキーを逆の順に離してOSErrorを投げる(
    inserted: int, released: list[KeyEvent]
) -> None:
    """KEY-COMB-06、KEY-SEQ-06。離すの送りを外すと落ちる"""
    send = FakeSend(inserted, len(released))
    with pytest.raises(OSError, match="途中まで"):
        WindowsKeyboard(send).press_all(["CONTROL", "A"])
    assert send.calls == [events_for_all(["CONTROL", "A"]), released]


@pytest.mark.skipif(sys.platform != "win32", reason="Windows だけ")
def test_INPUT構造体の大きさはWindowsが求める値と合う() -> None:
    """os-boundary: SendInput 戻り値 0（INPUT の大きさの誤り）"""
    from qata_agent.windows.keyboard import Input

    expected = 40 if ctypes.sizeof(ctypes.c_void_p) == 8 else 28
    assert ctypes.sizeof(Input) == expected
