"""画面の形と、画像の位置から Windows の座標への直し。docs/design/tap.md（TAP-POS）。"""

from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes
from typing import Any, cast

import pytest
from PIL import ImageGrab

from qata_agent.windows import screen as win_screen
from qata_agent.windows.screen import PositionOutOfScreenError, Rect, Screen

windows_only = pytest.mark.skipif(sys.platform != "win32", reason="Windows を読む")

# モニター1枚（1920 x 1080）
SINGLE = Screen(Rect(0, 0, 1920, 1080), (Rect(0, 0, 1920, 1080),))
# プライマリ（1920 x 1080）の左に、大きさの違うモニター（1280 x 720）を置く。
# 左のモニターの下（y が 720 から）は、仮想画面の中でもモニターのない隙間
LEFT = Screen(
    Rect(-1280, 0, 1920, 1080), (Rect(0, 0, 1920, 1080), Rect(-1280, 0, 0, 720))
)
# プライマリの上に、拡大率の違うモニター（3840 x 2160、縮めない画素）を置く
ABOVE = Screen(
    Rect(0, -2160, 3840, 1080), (Rect(0, 0, 1920, 1080), Rect(0, -2160, 3840, 0))
)

RANGE_SINGLE = "受け付ける範囲は 0 ≤ x < 1920、0 ≤ y < 1080（画像の幅と高さ）"


@pytest.mark.parametrize(
    ("screen", "x", "y", "expected"),
    [
        pytest.param(SINGLE, 0, 0, (0, 0), id="TAP-POS-01-origin"),
        pytest.param(SINGLE, 1919, 1079, (1919, 1079), id="TAP-POS-01-last"),
        pytest.param(LEFT, 0, 0, (-1280, 0), id="TAP-POS-05-left"),
        pytest.param(LEFT, 1280, 500, (0, 500), id="TAP-POS-05-primary"),
        pytest.param(ABOVE, 3839, 0, (3839, -2160), id="TAP-POS-06-scaled"),
        pytest.param(ABOVE, 100, 2160, (100, 0), id="TAP-POS-06-primary"),
    ],
)
def test_inside_is_converted(screen: Screen, x: int, y: int, expected: tuple[int, int]):
    """TAP-POS-01・TAP-POS-05・TAP-POS-06：画像の位置に仮想画面の左上を足す。"""
    assert screen.to_windows(x, y) == expected


@pytest.mark.parametrize(
    ("x", "y"),
    [
        pytest.param(1920, 0, id="TAP-POS-02-x-equals-width"),
        pytest.param(10**12, 10**12, id="TAP-POS-02-huge"),
        pytest.param(0, 1080, id="TAP-POS-03-y-equals-height"),
    ],
)
def test_outside_bounds_is_out_of_screen(x: int, y: int):
    """TAP-POS-02・TAP-POS-03：幅か高さの外。detail に範囲だけ。"""
    with pytest.raises(PositionOutOfScreenError) as info:
        SINGLE.to_windows(x, y)
    assert str(info.value) == f"位置が画面の外: {RANGE_SINGLE}"


def test_gap_between_monitors_is_out_of_screen():
    """TAP-POS-04：四角の中でも、モニターのない隙間は画面の外。"""
    with pytest.raises(PositionOutOfScreenError) as info:
        LEFT.to_windows(0, 720)
    assert str(info.value) == (
        "位置が画面の外: その位置にモニターがない。"
        "受け付ける範囲は 0 ≤ x < 3200、0 ≤ y < 1080（画像の幅と高さ）"
    )
    assert LEFT.to_windows(1279, 719) == (-1, 719)


# Windows でだけある、読む関数（_get_metrics など）に触るため
win = cast(Any, win_screen)


@windows_only
def test_read_screen_reports_empty_screen(monkeypatch: pytest.MonkeyPatch):
    """TAP-POS-07：幅や高さが 0 なら、読めなかったことにする。"""

    def zero(index: int) -> int:
        return 0

    monkeypatch.setattr(win, "_get_metrics", zero)
    with pytest.raises(OSError, match="幅 0・高さ 0"):
        win_screen.read_screen()


@windows_only
@pytest.mark.parametrize(
    "result",
    [pytest.param(0, id="null"), pytest.param(OSError("x"), id="raised")],
)
def test_dpi_context_failure_is_warned(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    result: int | Exception,
):
    """TAP-POS-08：拡大率を意識した状態にできなければ、警告を残して続ける。"""
    calls: list[object] = []

    def set_context(context: object) -> int:
        calls.append(context)
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(win, "_set_dpi_context", set_context)
    with win_screen.per_monitor_dpi():
        pass
    assert calls == [-3]  # 戻す相手がないので、戻さない
    assert "拡大率を意識した状態にできなかった" in caplog.text


@windows_only
def test_read_screen_matches_system_metrics():
    """TAP-POS-01・TAP-POS-09：仮想画面とモニターの四角を読む。モニターは仮想画面の中にある。"""
    with win_screen.per_monitor_dpi():
        screen = win_screen.read_screen()
    assert screen.width > 0
    assert screen.height > 0
    for m in screen.monitors:
        assert screen.bounds.contains(m.left, m.top)
        assert screen.bounds.contains(m.right - 1, m.bottom - 1)


@pytest.mark.real_screen
@windows_only
def test_read_screen_has_same_size_as_screenshot():
    """TAP-POS-06：読んだ幅と高さが、撮った画像の大きさと同じ。

    モニター2枚以上・拡大率を変えたときも同じになることを、人が手元で確かめる。
    """
    with win_screen.per_monitor_dpi():
        screen = win_screen.read_screen()
    assert ImageGrab.grab(all_screens=True).size == (screen.width, screen.height)


def enumerates(*rects: tuple[int, int, int, int], result: int = 1) -> Any:
    """EnumDisplayMonitors の偽物。rects をコールバックに順に渡し、result を返す。"""

    def enum(dc: object, clip: object, proc: Any, data: int) -> int:
        for rect in rects:
            proc(None, None, ctypes.pointer(wintypes.RECT(*rect)), data)
        return result

    return enum


@windows_only
@pytest.mark.parametrize(
    "enum",
    [
        pytest.param(enumerates(result=0), id="failed"),
        pytest.param(enumerates(), id="no-monitor"),
    ],
)
def test_monitors_not_listed_is_error(monkeypatch: pytest.MonkeyPatch, enum: Any):
    """TAP-POS-07：列挙の失敗とモニター 0 枚は、読めなかったことにする。"""
    monkeypatch.setattr(win, "_enum_monitors", enum)
    with pytest.raises(OSError, match=r"EnumDisplayMonitors|モニター 0 枚"):
        win_screen.read_screen()


@windows_only
def test_every_listed_monitor_is_counted(monkeypatch: pytest.MonkeyPatch):
    """列挙されたものは、目に見えない擬似モニターも含めて、どれもモニターに数える。"""
    monkeypatch.setattr(
        win, "_enum_monitors", enumerates((0, 0, 10, 10), (10, 0, 20, 10))
    )
    assert win_screen.read_screen().monitors == (
        Rect(0, 0, 10, 10),
        Rect(10, 0, 20, 10),
    )


@windows_only
def test_dpi_context_is_restored(monkeypatch: pytest.MonkeyPatch):
    """TAP-POS-09：拡大率を意識した状態にできたら、抜けるときに前の状態に戻す。"""
    calls: list[object] = []

    def set_context(context: object) -> int:
        calls.append(context)
        return 1234

    monkeypatch.setattr(win, "_set_dpi_context", set_context)
    with win_screen.per_monitor_dpi():
        assert calls == [-3]
    assert calls == [-3, 1234]
