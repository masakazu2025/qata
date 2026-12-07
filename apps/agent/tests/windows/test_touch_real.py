import io
import sys

import pytest
from PIL import Image

from qata_agent.windows.screen import WindowsScreen
from qata_agent.windows.touch import WindowsTouch

pytestmark = [
    pytest.mark.real_screen,
    pytest.mark.skipif(sys.platform != "win32", reason="Windows だけ"),
]


def test_TAP_POS_01_実機で読んだ画面の形の大きさは撮った画像の大きさと同じ() -> None:
    """TAP-POS-01。撮る側とタッチする側の座標の基準が同じことを確かめる"""
    shape = WindowsTouch().shape()
    image = Image.open(io.BytesIO(WindowsScreen().capture_png()))
    assert (shape.width, shape.height) == image.size
