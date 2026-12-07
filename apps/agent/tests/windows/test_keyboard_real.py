import ctypes
import sys

import pytest

from qata_agent.windows.keyboard import VK, WindowsKeyboard

pytestmark = [
    pytest.mark.real_screen,
    pytest.mark.skipif(sys.platform != "win32", reason="Windows だけ"),
]


def test_実機で押して離すと入力が受け付けられキーは押されたままにならない() -> None:
    """os-boundary: SendInput 通常のデスクトップ。影響しにくい F24 を使う"""
    WindowsKeyboard().press("F24")
    user32 = ctypes.WinDLL("user32")
    assert user32.GetAsyncKeyState(VK["F24"]) & 0x8000 == 0


def test_実機で同時押しして離すとどのキーも押されたままにならない() -> None:
    """os-boundary: SendInput 通常のデスクトップ（同時押し）。F23・F24 を使う"""
    WindowsKeyboard().press_all(["F23", "F24"])
    user32 = ctypes.WinDLL("user32")
    for name in ("F23", "F24"):
        assert user32.GetAsyncKeyState(VK[name]) & 0x8000 == 0
