from __future__ import annotations

import ctypes
import io
import sys

import pytest
from PIL import Image, ImageGrab

from qata_agent.screenshot import ScreenshotError, capture_png


def test_grab_failure_becomes_screenshot_error(monkeypatch):
    def fail(**kwargs):
        raise OSError("screen grab failed")

    monkeypatch.setattr(ImageGrab, "grab", fail)
    with pytest.raises(ScreenshotError, match="screen grab failed"):
        capture_png()


def test_grabs_all_screens(monkeypatch):
    seen = {}

    def grab(**kwargs):
        seen.update(kwargs)
        return Image.new("RGB", (5, 2))

    monkeypatch.setattr(ImageGrab, "grab", grab)
    image = Image.open(io.BytesIO(capture_png()))
    assert seen == {"all_screens": True}
    assert image.format == "PNG"
    assert image.size == (5, 2)


def virtual_screen_size() -> tuple[int, int]:
    """全モニターを合わせた範囲の大きさ（実際の画素）。"""
    user32 = ctypes.windll.user32  # type: ignore[attr-defined]
    set_context = user32.SetThreadDpiAwarenessContext
    set_context.restype = ctypes.c_void_p
    set_context.argtypes = [ctypes.c_void_p]
    per_monitor_aware_v2 = ctypes.c_void_p(-4)
    old = set_context(per_monitor_aware_v2)
    assert old, "モニターごとの DPI を意識した状態にできなかった"
    try:
        sm_cx_virtual, sm_cy_virtual = 78, 79
        return user32.GetSystemMetrics(sm_cx_virtual), user32.GetSystemMetrics(
            sm_cy_virtual
        )
    finally:
        set_context(ctypes.c_void_p(old))


@pytest.mark.skipif(sys.platform != "win32", reason="Windows の画面を撮る")
def test_real_capture_covers_all_monitors():
    image = Image.open(io.BytesIO(capture_png()))
    assert image.format == "PNG"
    assert image.size == virtual_screen_size()
