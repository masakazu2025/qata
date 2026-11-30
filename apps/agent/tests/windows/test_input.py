"""キーを押す処理。docs/design/key-press.md（KEY-COMB・KEY-SEND・KEY-RANGE）。"""

from __future__ import annotations

import ctypes
import sys
from typing import Any, cast

import pytest

from qata_agent.session import REASONS, ScreenState
from qata_agent.windows import input as win_input
from qata_agent.windows.input import InputError, press_key
from qata_agent.windows.keys import ScanCode

Event = tuple[ScanCode, bool]

windows_only = pytest.mark.skipif(sys.platform != "win32", reason="Windows に送る")


class Sender:
    """send_input の偽物。送られた入力を集め、決めた数を順に返す。"""

    def __init__(self, *accepted: tuple[int, int]) -> None:
        self.accepted = list(accepted)
        self.calls: list[list[Event]] = []

    def __call__(self, events: list[Event]) -> tuple[int, int]:
        self.calls.append(list(events))
        return self.accepted.pop(0)


def fake(
    monkeypatch: pytest.MonkeyPatch,
    state: ScreenState | Exception,
    *accepted: tuple[int, int],
) -> Sender:
    def screen_state() -> ScreenState:
        if isinstance(state, Exception):
            raise state
        return state

    sender = Sender(*accepted)
    monkeypatch.setattr(win_input, "screen_state", screen_state)
    monkeypatch.setattr(win_input, "send_input", sender)
    return sender


A = ScanCode(0x1E)


@pytest.mark.parametrize(
    "state",
    [
        pytest.param(ScreenState.LOCKED, id="ERR-CAUSE-22"),
        pytest.param(ScreenState.DISCONNECTED, id="ERR-CAUSE-23"),
        pytest.param(ScreenState.LOGGED_OFF, id="ERR-CAUSE-24"),
    ],
)
def test_not_deliverable_is_error_without_sending(
    monkeypatch: pytest.MonkeyPatch, state: ScreenState
):
    """KEY-COMB-01：押せない状態なら、送らずに input_failed。detail は状態の理由。"""
    sender = fake(monkeypatch, state)
    with pytest.raises(InputError) as info:
        press_key("KeyA")
    assert str(info.value) == "キーを押せなかった: " + REASONS[state]
    assert sender.calls == []


def test_press_and_release_in_one_call(monkeypatch: pytest.MonkeyPatch):
    """KEY-COMB-02・KEY-RANGE-03：押す入力と離す入力を、一回で続けて送る。"""
    sender = fake(monkeypatch, ScreenState.AVAILABLE, (2, 0))
    press_key("KeyA")
    assert sender.calls == [[(A, False), (A, True)]]


def test_state_check_failure_still_presses(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
):
    """KEY-COMB-03：調べる処理が例外なら、警告に残して押す。"""
    sender = fake(monkeypatch, OSError("query failed"), (2, 0))
    press_key("Enter")
    assert len(sender.calls) == 1
    assert "query failed" in caplog.text
    assert [r.levelname for r in caplog.records] == ["WARNING"]


def test_nothing_accepted_is_input_failed(monkeypatch: pytest.MonkeyPatch):
    """KEY-COMB-04・ERR-CAUSE-25：一つも受け付けなければ input_failed。離し直さない。"""
    sender = fake(monkeypatch, ScreenState.AVAILABLE, (0, 5))
    with pytest.raises(InputError) as info:
        press_key("KeyA")
    assert str(info.value) == (
        "キーを押せなかった: Windows が入力を受け付けなかった"
        "（送った 2 件のうち 0 件。エラー 5）"
    )
    assert len(sender.calls) == 1


def test_only_press_accepted_releases_again(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
):
    """KEY-COMB-05・ERR-CAUSE-25：押す入力だけ受け付けたら、離す入力をもう一度送る。"""
    sender = fake(monkeypatch, ScreenState.AVAILABLE, (1, 0), (1, 0))
    with pytest.raises(InputError, match="送った 2 件のうち 1 件"):
        press_key("KeyA")
    assert sender.calls == [[(A, False), (A, True)], [(A, True)]]
    assert "押されたまま" not in caplog.text


def test_release_not_accepted_is_logged(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
):
    """KEY-COMB-06・LOG-LEVEL-07：離し直しも受け付けなければ、押されたままかもと警告。"""
    sender = fake(monkeypatch, ScreenState.AVAILABLE, (1, 0), (0, 0))
    with pytest.raises(InputError, match="送った 2 件のうち 1 件"):
        press_key("KeyA")
    assert len(sender.calls) == 2
    assert "キーが押されたままのことがある" in caplog.text
    assert [r.levelname for r in caplog.records] == ["WARNING"]


def test_not_windows_cannot_send(monkeypatch: pytest.MonkeyPatch):
    """KEY-COMB-07・ERR-CAUSE-28：Windows でなければ送らずに input_failed。"""
    monkeypatch.setattr(win_input, "screen_state", lambda: ScreenState.AVAILABLE)
    monkeypatch.setattr(win_input.sys, "platform", "linux")
    with pytest.raises(InputError) as info:
        press_key("KeyA")
    assert str(info.value) == "キーを押せなかった: Windows でないので、キーを送れない"


# Windows でだけある、送る入力の形（_Input など）に触るため
win = cast(Any, win_input)


@windows_only
def test_input_struct_size():
    """KEY-RANGE-03：SendInput に渡す INPUT の大きさが、Windows の形と同じ。"""
    expected = 40 if ctypes.sizeof(ctypes.c_void_p) == 8 else 28
    assert ctypes.sizeof(win._Input) == expected


@windows_only
@pytest.mark.parametrize(
    ("scan", "up", "flags"),
    [
        pytest.param(ScanCode(0x1E), False, 0x0008, id="KEY-SEND-01-down"),
        pytest.param(ScanCode(0x1E), True, 0x0008 | 0x0002, id="KEY-SEND-01-up"),
        pytest.param(ScanCode(0x1C, True), False, 0x0008 | 0x0001, id="KEY-SEND-06"),
        pytest.param(ScanCode(0x4B, True), True, 0x000B, id="KEY-SEND-08-up"),
    ],
)
def test_key_input_uses_scan_code(scan: ScanCode, up: bool, flags: int):
    """KEY-SEND-01・KEY-SEND-06・KEY-SEND-08：スキャンコードで送り、E0 に拡張の印。"""
    event = win._key_input(scan, up)
    assert event.type == 1  # INPUT_KEYBOARD
    assert (event.u.ki.wVk, event.u.ki.wScan, event.u.ki.dwFlags) == (
        0,
        scan.code,
        flags,
    )


@windows_only
def test_send_windows_reports_count_and_error(monkeypatch: pytest.MonkeyPatch):
    """ERR-CAUSE-25：受け付けた数と、Windows のエラーの番号を返す。"""
    seen: list[tuple[int, int]] = []

    def send(count: int, inputs: object, size: int) -> int:
        seen.append((count, size))
        ctypes.set_last_error(5)
        return 0

    monkeypatch.setattr(win, "_send_input", send)
    assert win_input.send_input([(A, False), (A, True)]) == (0, 5)
    assert seen == [(2, ctypes.sizeof(win._Input))]


def windows_calls(
    monkeypatch: pytest.MonkeyPatch, *results: tuple[int, int] | Exception
) -> list[list[Event]]:
    """_send_windows を差し替え、順に results を返すか投げる。"""
    calls: list[list[Event]] = []

    def send(events: list[Event]) -> tuple[int, int]:
        calls.append(list(events))
        result = results[len(calls) - 1]
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(win_input, "screen_state", lambda: ScreenState.AVAILABLE)
    monkeypatch.setattr(win, "_send_windows", send)
    return calls


@windows_only
def test_send_call_raising_is_input_failed(monkeypatch: pytest.MonkeyPatch):
    """KEY-COMB-08・ERR-CAUSE-29：送る呼び出しが例外なら input_failed。"""
    windows_calls(monkeypatch, OSError("access denied"))
    with pytest.raises(InputError) as info:
        press_key("KeyA")
    assert str(info.value) == (
        "キーを押せなかった: キーを送る呼び出しが失敗した（OSError: access denied）"
    )


@windows_only
def test_release_call_raising_is_logged(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
):
    """KEY-COMB-09：離し直しの呼び出しが例外なら、KEY-COMB-06 と同じに扱う。"""
    calls = windows_calls(monkeypatch, (1, 0), ctypes.ArgumentError("bad"))
    with pytest.raises(InputError, match="送った 2 件のうち 1 件"):
        press_key("KeyA")
    assert calls == [[(A, False), (A, True)], [(A, True)]]
    assert "キーが押されたままのことがある" in caplog.text


@pytest.mark.real_screen
@windows_only
def test_real_press_is_accepted():
    """KEY-COMB-02：本物の画面で、Windows が押す入力と離す入力を受け付ける。

    F24 は、ふつう何にも割り当てられていないキー。ロックしていないデスクトップで回す。
    """
    press_key("F24")
