"""撮る処理の分かれ道。docs/design/screenshot.md（SHOT-COMB・SHOT-SEQ・SHOT-RANGE）。"""

from __future__ import annotations

import ctypes
import io
import sys

import pytest
from PIL import Image, ImageGrab

from qata_agent.session import ScreenState
from qata_agent.windows import screenshot
from qata_agent.windows.screenshot import REASONS, ScreenshotError, capture_png

NOT_VISIBLE = [
    pytest.param(ScreenState.LOCKED, id="locked"),
    pytest.param(ScreenState.DISCONNECTED, id="disconnected"),
    pytest.param(ScreenState.LOGGED_OFF, id="logged-off"),
]


def states(monkeypatch: pytest.MonkeyPatch, *values: ScreenState) -> list[ScreenState]:
    """screen_state が順に values を返すようにする。最後の値は繰り返す。"""
    seen: list[ScreenState] = []

    def state() -> ScreenState:
        value = values[min(len(seen), len(values) - 1)]
        seen.append(value)
        return value

    monkeypatch.setattr(screenshot, "screen_state", state)
    return seen


def grab_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(**kwargs: object) -> Image.Image:
        raise OSError("screen grab failed")

    monkeypatch.setattr(ImageGrab, "grab", fail)


def grab_returns(monkeypatch: pytest.MonkeyPatch) -> None:
    def grab(**kwargs: object) -> Image.Image:
        return Image.new("RGB", (5, 2))

    monkeypatch.setattr(ImageGrab, "grab", grab)


@pytest.mark.parametrize("state", NOT_VISIBLE)
def test_not_visible_is_error_without_grabbing(
    monkeypatch: pytest.MonkeyPatch, state: ScreenState
):
    """SHOT-COMB-01・SHOT-SEQ-02・ERR-CAUSE-05・ERR-CAUSE-06・ERR-CAUSE-07：撮る前に撮れなければ、撮らない。"""
    seen = states(monkeypatch, state)

    def grab(**kwargs: object) -> Image.Image:
        raise AssertionError("撮らない")

    monkeypatch.setattr(ImageGrab, "grab", grab)
    with pytest.raises(ScreenshotError) as info:
        capture_png()
    assert str(info.value) == "画面を撮れなかった: " + REASONS[state]
    assert len(seen) == 1


def test_grabs_all_screens(monkeypatch: pytest.MonkeyPatch):
    """SHOT-COMB-02・SHOT-SEQ-01：撮る前もあとも撮れれば、全モニターを撮って PNG。"""
    seen_states = states(monkeypatch, ScreenState.AVAILABLE)
    seen: dict[str, object] = {}

    def grab(**kwargs: object) -> Image.Image:
        seen.update(kwargs)
        return Image.new("RGB", (5, 2))

    monkeypatch.setattr(ImageGrab, "grab", grab)
    image = Image.open(io.BytesIO(capture_png()))
    assert seen == {"all_screens": True}
    assert image.format == "PNG"
    assert image.size == (5, 2)
    assert len(seen_states) == 2


@pytest.mark.parametrize("state", NOT_VISIBLE)
def test_not_visible_after_grabbing_does_not_return_image(
    monkeypatch: pytest.MonkeyPatch, state: ScreenState
):
    """SHOT-COMB-03・SHOT-SEQ-04・ERR-CAUSE-08：撮る間に撮れなくなったら返さない。"""
    seen = states(monkeypatch, ScreenState.AVAILABLE, state)
    grab_returns(monkeypatch)
    with pytest.raises(ScreenshotError) as info:
        capture_png()
    assert str(info.value) == "画面を撮れなかった: " + REASONS[state]
    assert len(seen) == 2


def test_grab_failure_becomes_screenshot_error(monkeypatch: pytest.MonkeyPatch):
    """SHOT-COMB-04・SHOT-SEQ-03・ERR-CAUSE-09：撮る処理の例外の文を detail に。"""
    seen = states(monkeypatch, ScreenState.AVAILABLE)
    grab_fails(monkeypatch)
    with pytest.raises(ScreenshotError) as info:
        capture_png()
    assert str(info.value) == "画面を撮れなかった: screen grab failed"
    assert len(seen) == 2


@pytest.mark.parametrize("state", NOT_VISIBLE)
def test_grab_failure_while_not_visible_reports_state(
    monkeypatch: pytest.MonkeyPatch, state: ScreenState
):
    """SHOT-COMB-05・ERR-CAUSE-10：撮る処理が失敗し、調べ直すと撮れないなら、その理由。"""
    states(monkeypatch, ScreenState.AVAILABLE, state)
    grab_fails(monkeypatch)
    with pytest.raises(ScreenshotError) as info:
        capture_png()
    assert str(info.value) == "画面を撮れなかった: " + REASONS[state]


def test_state_check_failure_still_grabs(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
):
    """SHOT-COMB-06・STATE-READ-07・LOG-LEVEL-02：調べる処理が例外なら、警告に残して撮る。"""

    def broken() -> ScreenState:
        raise OSError("query failed")

    monkeypatch.setattr(screenshot, "screen_state", broken)
    grab_returns(monkeypatch)
    image = Image.open(io.BytesIO(capture_png()))
    assert image.size == (5, 2)
    assert "query failed" in caplog.text
    assert all(r.levelname == "WARNING" for r in caplog.records)


def test_png_encoding_failure_is_not_screenshot_error(monkeypatch: pytest.MonkeyPatch):
    """SHOT-COMB-07：PNG にできないときは ScreenshotError にしない（口で 500）。"""

    class Broken:
        def save(self, *args: object, **kwargs: object) -> None:
            raise ValueError("encoder failed")

    def grab(**kwargs: object) -> Broken:
        return Broken()

    states(monkeypatch, ScreenState.AVAILABLE)
    monkeypatch.setattr(ImageGrab, "grab", grab)
    with pytest.raises(ValueError, match="encoder failed"):
        capture_png()


def test_every_state_but_available_has_reason():
    """ERR-CAUSE-05・ERR-CAUSE-06・ERR-CAUSE-07：状態ごとに detail の文がある。"""
    assert set(REASONS) == set(ScreenState) - {ScreenState.AVAILABLE}
    assert "ロック" in REASONS[ScreenState.LOCKED]
    assert "画面に出ていない" in REASONS[ScreenState.DISCONNECTED]
    assert "ログオフ" in REASONS[ScreenState.LOGGED_OFF]


def virtual_screen_size() -> tuple[int, int]:
    """全モニターを合わせた範囲の大きさ（実際の画素）。"""
    # ctypes.windll は Windows でだけあるので、ほかの台の型では見えない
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


@pytest.mark.real_screen
@pytest.mark.skipif(sys.platform != "win32", reason="Windows の画面を撮る")
def test_real_capture_covers_all_monitors():
    """SHOT-RANGE-01・SHOT-COMB-02：本物の画面で、仮想画面の実際の画素の大きさに撮る。"""
    image = Image.open(io.BytesIO(capture_png()))
    assert image.format == "PNG"
    assert image.size == virtual_screen_size()
