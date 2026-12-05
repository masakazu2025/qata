"""タップする処理。docs/design/tap.md（TAP-COMB・TAP-POS-07）、docs/os-boundary.md。"""

from __future__ import annotations

import ctypes
import sys
from typing import Any, cast

import pytest

from qata_agent.session import REASONS, ScreenState
from qata_agent.windows import input as win_input
from qata_agent.windows import touch as win_touch
from qata_agent.windows.input import InputError
from qata_agent.windows.screen import PositionOutOfScreenError, Rect, Screen
from qata_agent.windows.touch import DOWN, UP, tap

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows に送る")

Result = tuple[bool, int] | Exception
SCREEN = Screen(Rect(-100, 0, 200, 50), (Rect(-100, 0, 200, 50),))


class Fake:
    """Windows に送るところの偽物。呼ばれた順に記録し、決めた結果を返すか投げる。"""

    def __init__(self, init: Result, *sends: Result) -> None:
        self.init = init
        self.sends = list(sends)
        self.calls: list[tuple[str, tuple[int, int] | None, int | None]] = []

    @staticmethod
    def _give(result: Result) -> tuple[bool, int]:
        if isinstance(result, Exception):
            raise InputError(f"タップできなかった: 失敗（{result}）")
        return result

    def initialize(self) -> tuple[bool, int]:
        self.calls.append(("init", None, None))
        return self._give(self.init)

    def send_touch(self, point: tuple[int, int], flags: int) -> tuple[bool, int]:
        self.calls.append(("send", point, flags))
        return self._give(self.sends.pop(0))


def fake(
    monkeypatch: pytest.MonkeyPatch,
    state: ScreenState | Exception = ScreenState.AVAILABLE,
    init: Result = (True, 0),
    *sends: Result,
) -> Fake:
    def screen_state() -> ScreenState:
        if isinstance(state, Exception):
            raise state
        return state

    f = Fake(init, *sends)
    monkeypatch.setattr(win_input, "screen_state", screen_state)
    monkeypatch.setattr(win_touch, "read_screen", lambda: SCREEN)
    monkeypatch.setattr(win_touch, "initialize", f.initialize)
    monkeypatch.setattr(win_touch, "send_touch", f.send_touch)
    return f


TAPPED = [("init", None, None), ("send", (-90, 5), DOWN), ("send", (-90, 5), UP)]


@pytest.mark.parametrize(
    "state",
    [
        pytest.param(ScreenState.LOCKED, id="locked"),
        pytest.param(ScreenState.DISCONNECTED, id="disconnected"),
        pytest.param(ScreenState.LOGGED_OFF, id="logged-off"),
    ],
)
def test_not_deliverable_is_error_without_sending(
    monkeypatch: pytest.MonkeyPatch, state: ScreenState
):
    """TAP-COMB-01：タップできない状態なら、範囲も見ずに送らない。"""
    f = fake(monkeypatch, state)
    with pytest.raises(InputError) as info:
        tap(10**9, 0)  # 範囲の外でも、状態が先
    assert str(info.value) == "タップできなかった: " + REASONS[state]
    assert f.calls == []


def test_touch_down_and_up(monkeypatch: pytest.MonkeyPatch):
    """TAP-COMB-02：初期化して、触れる・離すを続けて送る。"""
    f = fake(monkeypatch, ScreenState.AVAILABLE, (True, 0), (True, 0), (True, 0))
    tap(10, 5)
    assert f.calls == TAPPED


def test_state_check_failure_still_taps(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
):
    """TAP-COMB-03：調べる処理が例外なら、警告に残してタップする。"""
    f = fake(monkeypatch, OSError("query failed"), (True, 0), (True, 0), (True, 0))
    tap(10, 5)
    assert f.calls == TAPPED
    assert "query failed" in caplog.text
    assert [r.levelname for r in caplog.records] == ["WARNING"]


def test_out_of_screen_is_not_sent(monkeypatch: pytest.MonkeyPatch):
    """TAP-COMB-04：範囲の外なら、初期化もせずに position_out_of_screen。"""
    f = fake(monkeypatch)
    with pytest.raises(PositionOutOfScreenError):
        tap(300, 0)
    assert f.calls == []


def test_screen_not_readable_is_input_failed(monkeypatch: pytest.MonkeyPatch):
    """TAP-POS-07：画面の形を読めなければ、送らずに input_failed。"""
    f = fake(monkeypatch)

    def fail() -> Screen:
        raise OSError("幅 0・高さ 0・モニター 0 枚")

    monkeypatch.setattr(win_touch, "read_screen", fail)
    with pytest.raises(InputError) as info:
        tap(0, 0)
    assert str(info.value) == (
        "タップできなかった: 画面の大きさを読めなかった"
        "（OSError: 幅 0・高さ 0・モニター 0 枚）"
    )
    assert f.calls == []


REJECTED = "タップできなかった: Windows がタッチの入力を受け付けなかった"


def test_initialize_rejected(monkeypatch: pytest.MonkeyPatch):
    """TAP-COMB-05：タッチの入力を使えなければ、触れずに input_failed。"""
    f = fake(monkeypatch, ScreenState.AVAILABLE, (False, 5))
    with pytest.raises(InputError) as info:
        tap(0, 0)
    assert str(info.value) == f"{REJECTED}（タッチの入力を使えない。エラー 5）"
    assert f.calls == [("init", None, None)]


def test_down_rejected(monkeypatch: pytest.MonkeyPatch):
    """TAP-COMB-06：触れる入力を受け付けなければ、離す入力は送らない。"""
    f = fake(monkeypatch, ScreenState.AVAILABLE, (True, 0), (False, 87))
    with pytest.raises(InputError) as info:
        tap(10, 5)
    assert str(info.value) == f"{REJECTED}（触れる入力。エラー 87）"
    assert f.calls == TAPPED[:2]


def test_up_rejected_releases_again(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
):
    """TAP-COMB-07：離す入力を受け付けなければ、もう一度離す。"""
    f = fake(
        monkeypatch, ScreenState.AVAILABLE, (True, 0), (True, 0), (False, 5), (True, 0)
    )
    with pytest.raises(InputError) as info:
        tap(10, 5)
    assert str(info.value) == f"{REJECTED}（離す入力。エラー 5）"
    assert f.calls == [*TAPPED, TAPPED[2]]
    assert "触れたまま" not in caplog.text


def test_up_not_ready_releases_again(monkeypatch: pytest.MonkeyPatch):
    """TAP-COMB-07：ERROR_NOT_READY（21）でも、一度送り直して input_failed。"""
    f = fake(
        monkeypatch, ScreenState.AVAILABLE, (True, 0), (True, 0), (False, 21), (True, 0)
    )
    with pytest.raises(InputError, match="離す入力。エラー 21"):
        tap(10, 5)
    assert f.calls == [*TAPPED, TAPPED[2]]


@pytest.mark.parametrize(
    "again",
    [pytest.param((False, 5), id="rejected"), pytest.param(OSError("x"), id="raised")],
)
def test_release_not_accepted_is_logged(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, again: Result
):
    """TAP-COMB-08：離し直しも通らなければ、触れたままかもと警告。"""
    fake(monkeypatch, ScreenState.AVAILABLE, (True, 0), (True, 0), (False, 5), again)
    with pytest.raises(InputError, match="離す入力"):
        tap(10, 5)
    assert "画面に触れたままのことがある" in caplog.text
    assert [r.levelname for r in caplog.records] == ["WARNING"]


@pytest.mark.parametrize(
    ("again", "warned"),
    [
        pytest.param((True, 0), False, id="released"),
        pytest.param((False, 5), True, id="not"),
    ],
)
def test_up_call_raising_releases_again(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    again: Result,
    warned: bool,
):
    """TAP-COMB-11：離す呼び出しが例外でも、離し直して input_failed。"""
    f = fake(
        monkeypatch, ScreenState.AVAILABLE, (True, 0), (True, 0), OSError("x"), again
    )
    with pytest.raises(InputError, match="失敗"):
        tap(10, 5)
    assert f.calls == [*TAPPED, TAPPED[2]]
    assert ("画面に触れたままのことがある" in caplog.text) is warned


def test_not_windows_cannot_send(monkeypatch: pytest.MonkeyPatch):
    """TAP-COMB-09：Windows でなければ送らずに input_failed。"""
    f = fake(monkeypatch)
    monkeypatch.setattr(win_touch.sys, "platform", "linux")
    with pytest.raises(InputError) as info:
        tap(0, 0)
    assert str(info.value) == (
        "タップできなかった: Windows でないので、タッチの入力を送れない"
    )
    assert f.calls == []


# Windows でだけある、送る入力の形（_PointerTouchInfo など）に触るため
win = cast(Any, win_touch)


@pytest.mark.parametrize(
    "name", [pytest.param("_initialize", id="init"), pytest.param("_inject", id="send")]
)
def test_call_raising_is_input_failed(monkeypatch: pytest.MonkeyPatch, name: str):
    """TAP-COMB-10：送る呼び出しが例外なら input_failed。"""

    def fail(*args: object) -> int:
        raise OSError("access denied")

    monkeypatch.setattr(win, name, fail)

    def call() -> object:
        if name == "_initialize":
            return win_touch.initialize()
        return win_touch.send_touch((0, 0), DOWN)

    with pytest.raises(InputError) as info:
        call()
    assert str(info.value) == (
        "タップできなかった: タッチの入力を送る呼び出しが失敗した"
        "（OSError: access denied）"
    )


def test_touch_info_struct_size():
    """InjectTouchInput に渡す形の大きさが、Windows と同じ。"""
    expected = 144 if ctypes.sizeof(ctypes.c_void_p) == 8 else 136
    assert ctypes.sizeof(win._PointerTouchInfo) == expected


@pytest.mark.parametrize(
    "flags",
    [pytest.param(DOWN, id="down"), pytest.param(UP, id="up")],
)
def test_touch_info_is_one_finger_touch(flags: int):
    """タッチで、送る先を選ばない。"""
    info = win._touch_info((-90, 5), flags)
    p = info.pointerInfo
    assert (p.pointerType, p.pointerId, p.pointerFlags) == (2, 0, flags)
    assert (p.ptPixelLocation.x, p.ptPixelLocation.y) == (-90, 5)
    assert not p.hwndTarget
    assert info.touchMask == 0
    assert DOWN == 0x00010006
    assert UP == 0x00040000


def test_initialize_without_feedback(monkeypatch: pytest.MonkeyPatch):
    """指 1 本・跡を出さない（TOUCH_FEEDBACK_NONE）で初期化する。"""
    seen: list[tuple[int, int]] = []

    def initialize(count: int, mode: int) -> int:
        seen.append((count, mode))
        ctypes.set_last_error(0)
        return 1

    monkeypatch.setattr(win, "_initialize", initialize)
    assert win_touch.initialize() == (True, 0)
    assert seen == [(1, 3)]


def test_send_reports_result_and_error(monkeypatch: pytest.MonkeyPatch):
    """受け付けたかと、Windows のエラーの番号を返す。"""

    def inject(count: int, info: object) -> int:
        ctypes.set_last_error(87)
        return 0

    monkeypatch.setattr(win, "_inject", inject)
    assert win_touch.send_touch((0, 0), DOWN) == (False, 87)


@pytest.mark.real_screen
def test_real_initialize_is_accepted():
    """本物の画面で、Windows がタッチの入力の初期化を受け付ける。

    初期化だけで、タップはしない（人の前面のウィンドウに働きかけないため）。
    """
    assert win_touch.initialize()[0]
