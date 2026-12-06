import ctypes
import io
import sys

import pytest
from PIL import Image

from qata_agent.core.screen import ScreenState
from qata_agent.windows.screen import WindowsScreen

pytestmark = [
    pytest.mark.real_screen,
    pytest.mark.skipif(sys.platform != "win32", reason="Windows だけ"),
]


def test_ロックしていないデスクトップで画面の状態を読むと使えるになる() -> None:
    assert WindowsScreen().read_state() is ScreenState.AVAILABLE


def test_撮った画像は仮想画面の実際の画素の大きさのPNGになる() -> None:
    png = WindowsScreen().capture_png()
    image = Image.open(io.BytesIO(png))
    assert image.format == "PNG"
    # 拡大率で縮めない画素で仮想画面の大きさを読む（PER_MONITOR_AWARE_V2）
    user32 = ctypes.WinDLL("user32")
    user32.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
    user32.SetThreadDpiAwarenessContext.argtypes = [ctypes.c_void_p]
    old = user32.SetThreadDpiAwarenessContext(-4)
    try:
        size = (user32.GetSystemMetrics(78), user32.GetSystemMetrics(79))
    finally:
        user32.SetThreadDpiAwarenessContext(old)
    assert image.size == size
