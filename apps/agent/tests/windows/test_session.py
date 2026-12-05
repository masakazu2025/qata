"""Windows から画面の状態の値を読む。docs/os-boundary.md。"""

from __future__ import annotations

import ctypes
import sys
from collections.abc import Callable
from typing import Any, cast

import pytest

from qata_agent.session import ScreenState, classify
from qata_agent.windows import session
from qata_agent.windows.session import WTS_ACTIVE, WTS_SESSIONSTATE_LOCK

WTS_DISCONNECTED = 4

# Windows でだけある、問い合わせの中身（_query など）に触るため
win = cast(Any, session)
windows_only = pytest.mark.skipif(
    sys.platform != "win32", reason="Windows のセッションを調べる"
)


def returns(value: object) -> Callable[..., object]:
    """どんな引数で呼ばれても value を返す、Windows の API の偽物。"""

    def stub(*args: object) -> object:
        return value

    return stub


def collect(into: list[int]) -> Callable[[int], None]:
    """渡されたハンドルを into に集める、閉じる API の偽物。"""
    return into.append


@pytest.mark.real_screen
@windows_only
def test_real_session_info_is_read():
    """本物のセッションで、どの値も読める。"""
    info = win.read_session_info()
    assert info.user_name
    assert info.connect_state == WTS_ACTIVE
    assert info.own_desktop == info.input_desktop


@pytest.fixture
def freed(monkeypatch: pytest.MonkeyPatch) -> list[int | None]:
    """WTSFreeMemory に渡されたアドレスを集める（本物は呼ばない）。"""
    seen: list[int | None] = []

    def free(pointer: ctypes.c_void_p) -> None:
        seen.append(pointer.value)

    monkeypatch.setattr(win, "_free", free)
    return seen


@windows_only
def test_session_query_failure_is_unread(
    monkeypatch: pytest.MonkeyPatch, freed: list[int | None]
):
    """問い合わせが失敗したら、セッションの値は None。領域は放さない。"""
    monkeypatch.setattr(win, "_query", returns(False))
    info = win.read_session_info()
    assert (info.user_name, info.connect_state, info.session_flags) == (
        None,
        None,
        None,
    )
    assert freed == []
    assert classify(info) is ScreenState.AVAILABLE


@windows_only
def test_session_level_other_than_1_is_unread(
    monkeypatch: pytest.MonkeyPatch, freed: list[int | None]
):
    """Level が 1 でなければ、値は None。読んだ領域は放す。"""
    data = win._WtsInfoExW()
    data.Level = 2
    address = ctypes.addressof(data)

    def query(*args: Any) -> bool:
        args[3]._obj.value = address  # byref で渡された c_void_p（4 つ目）に書く
        return True

    monkeypatch.setattr(win, "_query", query)
    assert win._read_session() is None
    assert freed == [address]


@windows_only
def test_session_level_1_is_read(
    monkeypatch: pytest.MonkeyPatch, freed: list[int | None]
):
    """Level 1 の値を読み、読んだ領域は放す。"""
    data = win._WtsInfoExW()
    data.Level = 1
    level1 = data.Data.WTSInfoExLevel1
    level1.UserName = "tester"
    level1.SessionState = WTS_DISCONNECTED
    level1.SessionFlags = WTS_SESSIONSTATE_LOCK
    address = ctypes.addressof(data)

    def query(*args: Any) -> bool:
        args[3]._obj.value = address
        return True

    monkeypatch.setattr(win, "_query", query)
    assert win._read_session() == ("tester", WTS_DISCONNECTED, WTS_SESSIONSTATE_LOCK)
    assert freed == [address]


@windows_only
def test_input_desktop_not_opened_is_unread(monkeypatch: pytest.MonkeyPatch):
    """入力のデスクトップを開けなければ None。閉じる処理は呼ばない。"""
    closed: list[int] = []
    monkeypatch.setattr(win, "_open_input_desktop", returns(None))
    monkeypatch.setattr(win, "_close_desktop", collect(closed))
    assert win._input_desktop() is None
    assert closed == []


@windows_only
def test_input_desktop_name_unread_still_closes(monkeypatch: pytest.MonkeyPatch):
    """名前を読めなければ None。開いたデスクトップは閉じる。"""
    closed: list[int] = []
    monkeypatch.setattr(win, "_open_input_desktop", returns(1234))
    monkeypatch.setattr(win, "_get_object_info", returns(False))
    monkeypatch.setattr(win, "_close_desktop", collect(closed))
    assert win._input_desktop() is None
    assert closed == [1234]


@windows_only
@pytest.mark.parametrize("cause", ["no-handle", "no-name"])
def test_own_desktop_unread(monkeypatch: pytest.MonkeyPatch, cause: str):
    """このプロセスのデスクトップを読めなければ None。"""
    if cause == "no-handle":
        monkeypatch.setattr(win, "_get_thread_desktop", returns(None))
    else:
        monkeypatch.setattr(win, "_get_object_info", returns(False))
    assert win._own_desktop() is None


@windows_only
def test_close_desktop_failure_is_ignored(monkeypatch: pytest.MonkeyPatch):
    """デスクトップを閉じる呼び出しが失敗しても、読んだ名前を使う。"""
    monkeypatch.setattr(win, "_open_input_desktop", returns(1234))
    monkeypatch.setattr(win, "_desktop_name", returns("Default"))
    monkeypatch.setattr(win, "_close_desktop", returns(False))
    assert win._input_desktop() == "Default"
