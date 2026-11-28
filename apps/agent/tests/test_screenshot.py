from __future__ import annotations

import ctypes
import io
import sys

import pytest
from PIL import Image, ImageGrab

from qata_agent import screenshot
from qata_agent.screenshot import REASONS, ScreenshotError, capture_png
from qata_agent.session import ScreenState


def states(monkeypatch, *values: ScreenState) -> list[ScreenState]:
    """screen_state が順に values を返すようにする。最後の値は繰り返す。"""
    seen: list[ScreenState] = []

    def state() -> ScreenState:
        value = values[min(len(seen), len(values) - 1)]
        seen.append(value)
        return value

    monkeypatch.setattr(screenshot, "screen_state", state)
    return seen


@pytest.fixture
def available(monkeypatch):
    states(monkeypatch, ScreenState.AVAILABLE)


def test_grab_failure_becomes_screenshot_error(monkeypatch, available):
    def fail(**kwargs):
        raise OSError("screen grab failed")

    monkeypatch.setattr(ImageGrab, "grab", fail)
    with pytest.raises(ScreenshotError, match="screen grab failed"):
        capture_png()


def test_grabs_all_screens(monkeypatch, available):
    seen = {}

    def grab(**kwargs):
        seen.update(kwargs)
        return Image.new("RGB", (5, 2))

    monkeypatch.setattr(ImageGrab, "grab", grab)
    image = Image.open(io.BytesIO(capture_png()))
    assert seen == {"all_screens": True}
    assert image.format == "PNG"
    assert image.size == (5, 2)


@pytest.mark.parametrize(
    "state",
    [ScreenState.LOCKED, ScreenState.DISCONNECTED, ScreenState.LOGGED_OFF],
)
def test_not_visible_is_error_without_grabbing(monkeypatch, state):
    states(monkeypatch, state)

    def grab(**kwargs):
        raise AssertionError("撮らない")

    monkeypatch.setattr(ImageGrab, "grab", grab)
    with pytest.raises(ScreenshotError) as info:
        capture_png()
    assert str(info.value) == "画面を撮れなかった: " + REASONS[state]


def test_locked_while_grabbing_does_not_return_image(monkeypatch):
    seen = states(monkeypatch, ScreenState.AVAILABLE, ScreenState.LOCKED)
    monkeypatch.setattr(ImageGrab, "grab", lambda **kwargs: Image.new("RGB", (5, 2)))
    with pytest.raises(ScreenshotError, match="ロック"):
        capture_png()
    assert len(seen) == 2


def test_grab_failure_while_locking_reports_lock(monkeypatch):
    states(monkeypatch, ScreenState.AVAILABLE, ScreenState.LOCKED)

    def fail(**kwargs):
        raise OSError("screen grab failed")

    monkeypatch.setattr(ImageGrab, "grab", fail)
    with pytest.raises(ScreenshotError, match="ロック"):
        capture_png()


def test_state_check_failure_still_grabs(monkeypatch, caplog):
    def broken() -> ScreenState:
        raise OSError("query failed")

    monkeypatch.setattr(screenshot, "screen_state", broken)
    monkeypatch.setattr(ImageGrab, "grab", lambda **kwargs: Image.new("RGB", (5, 2)))
    image = Image.open(io.BytesIO(capture_png()))
    assert image.size == (5, 2)
    assert "query failed" in caplog.text


def test_every_state_but_available_has_reason():
    assert set(REASONS) == set(ScreenState) - {ScreenState.AVAILABLE}
    assert "ロック" in REASONS[ScreenState.LOCKED]
    assert "ログオフ" in REASONS[ScreenState.LOGGED_OFF]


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
