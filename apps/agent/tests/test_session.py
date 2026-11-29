"""画面の状態の見分け。docs/design/screen-state.md（STATE-COMB・STATE-READ）。"""

from __future__ import annotations

import ctypes
import dataclasses
import sys
from collections.abc import Callable
from typing import Any, cast

import pytest

from qata_agent import session
from qata_agent.session import (
    WTS_ACTIVE,
    WTS_SESSIONSTATE_LOCK,
    ScreenState,
    SessionInfo,
    classify,
    screen_state,
)

WTS_DISCONNECTED = 4
WTS_SESSIONSTATE_UNLOCK = 1
WTS_SESSIONSTATE_UNKNOWN = -1

UNLOCKED = SessionInfo(
    user_name="tester",
    connect_state=WTS_ACTIVE,
    session_flags=WTS_SESSIONSTATE_UNLOCK,
    input_desktop="Default",
    own_desktop="Default",
)

# Windows でだけある、問い合わせの中身（_query など）に触るため
win = cast(Any, session)
windows_only = pytest.mark.skipif(
    sys.platform != "win32", reason="Windows のセッションを調べる"
)


def with_(**changes: Any) -> SessionInfo:
    return dataclasses.replace(UNLOCKED, **changes)


def returns(value: object) -> Callable[..., object]:
    """どんな引数で呼ばれても value を返す、Windows の API の偽物。"""

    def stub(*args: object) -> object:
        return value

    return stub


def collect(into: list[int]) -> Callable[[int], None]:
    """渡されたハンドルを into に集める、閉じる API の偽物。"""
    return into.append


@pytest.mark.parametrize(
    ("info", "expected"),
    [
        # サインインしているユーザーがいない（サービスのセッションなど）。最初に見る
        pytest.param(
            with_(user_name="", connect_state=WTS_DISCONNECTED, input_desktop=None),
            ScreenState.LOGGED_OFF,
            id="STATE-COMB-01-disconnected",
        ),
        pytest.param(
            with_(user_name="", session_flags=WTS_SESSIONSTATE_LOCK),
            ScreenState.LOGGED_OFF,
            id="STATE-COMB-01-locked",
        ),
        pytest.param(with_(user_name=""), ScreenState.LOGGED_OFF, id="STATE-COMB-01"),
        # ユーザーの切り替え・リモートデスクトップの切断
        pytest.param(
            with_(connect_state=WTS_DISCONNECTED),
            ScreenState.DISCONNECTED,
            id="STATE-COMB-02",
        ),
        pytest.param(
            with_(user_name=None, connect_state=WTS_DISCONNECTED),
            ScreenState.DISCONNECTED,
            id="STATE-COMB-02-no-user",
        ),
        pytest.param(
            with_(connect_state=WTS_DISCONNECTED, session_flags=WTS_SESSIONSTATE_LOCK),
            ScreenState.DISCONNECTED,
            id="STATE-COMB-02-locked",
        ),
        # ロック中：セッションの印か、入力のデスクトップのどちらかで分かる
        pytest.param(
            with_(session_flags=WTS_SESSIONSTATE_LOCK),
            ScreenState.LOCKED,
            id="STATE-COMB-03",
        ),
        pytest.param(
            with_(session_flags=WTS_SESSIONSTATE_LOCK, input_desktop=None),
            ScreenState.LOCKED,
            id="STATE-COMB-03-no-input-desktop",
        ),
        pytest.param(
            with_(connect_state=None, session_flags=WTS_SESSIONSTATE_LOCK),
            ScreenState.LOCKED,
            id="STATE-COMB-03-no-connect-state",
        ),
        pytest.param(
            with_(input_desktop="Winlogon"), ScreenState.LOCKED, id="STATE-COMB-04"
        ),
        pytest.param(
            with_(session_flags=WTS_SESSIONSTATE_UNKNOWN, input_desktop="Winlogon"),
            ScreenState.LOCKED,
            id="STATE-COMB-04-unknown-flags",
        ),
        pytest.param(
            with_(session_flags=None, input_desktop="Winlogon"),
            ScreenState.LOCKED,
            id="STATE-COMB-04-no-flags",
        ),
        # 撮れる
        pytest.param(UNLOCKED, ScreenState.AVAILABLE, id="STATE-COMB-05"),
        pytest.param(
            with_(session_flags=WTS_SESSIONSTATE_UNKNOWN),
            ScreenState.AVAILABLE,
            id="STATE-COMB-05-unknown-flags",
        ),
        pytest.param(
            with_(user_name=None, connect_state=None, session_flags=None),
            ScreenState.AVAILABLE,
            id="STATE-COMB-05-session-unread",
        ),
        # 入力のデスクトップを開けなかっただけなら、撮れる側に倒す
        pytest.param(
            with_(input_desktop=None), ScreenState.AVAILABLE, id="STATE-COMB-06"
        ),
        pytest.param(
            with_(session_flags=WTS_SESSIONSTATE_UNKNOWN, input_desktop=None),
            ScreenState.AVAILABLE,
            id="STATE-COMB-06-unknown-flags",
        ),
        pytest.param(
            with_(own_desktop=None), ScreenState.AVAILABLE, id="STATE-COMB-07"
        ),
        pytest.param(
            with_(own_desktop=None, input_desktop="Winlogon"),
            ScreenState.AVAILABLE,
            id="STATE-COMB-07-input-differs",
        ),
        # 何も読めない
        pytest.param(SessionInfo(), ScreenState.AVAILABLE, id="STATE-COMB-08"),
    ],
)
def test_classify(info: SessionInfo, expected: ScreenState):
    """STATE-COMB-01〜08：上の行から順に見て、最初に当てはまった行で決まる。"""
    assert classify(info) is expected


def test_not_windows_is_available(monkeypatch: pytest.MonkeyPatch):
    """STATE-READ-08：Windows でなければ、調べずに撮れるとする。"""

    def read() -> SessionInfo:
        raise AssertionError("調べない")

    monkeypatch.setattr(session.sys, "platform", "linux")
    monkeypatch.setattr(session, "_read_session_info", read, raising=False)
    assert screen_state() is ScreenState.AVAILABLE


@pytest.mark.real_screen
@windows_only
def test_real_session_is_available():
    """STATE-READ-01：本物のセッション。テストはロックしていないデスクトップで回す。"""
    assert screen_state() is ScreenState.AVAILABLE


@pytest.mark.real_screen
@windows_only
def test_real_session_info_is_read():
    """STATE-READ-01：本物のセッションで、どの値も読める。"""
    info = win._read_session_info()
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
    """STATE-READ-02：問い合わせが失敗したら、セッションの値は None。領域は放さない。"""
    monkeypatch.setattr(win, "_query", returns(False))
    info = win._read_session_info()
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
    """STATE-READ-03：Level が 1 でなければ、値は None。読んだ領域は放す。"""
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
    """STATE-READ-01：Level 1 の値を読み、読んだ領域は放す。"""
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
    """STATE-READ-04：入力のデスクトップを開けなければ None。閉じる処理は呼ばない。"""
    closed: list[int] = []
    monkeypatch.setattr(win, "_open_input_desktop", returns(None))
    monkeypatch.setattr(win, "_close_desktop", collect(closed))
    assert win._input_desktop() is None
    assert closed == []


@windows_only
def test_input_desktop_name_unread_still_closes(monkeypatch: pytest.MonkeyPatch):
    """STATE-READ-05：名前を読めなければ None。開いたデスクトップは閉じる。"""
    closed: list[int] = []
    monkeypatch.setattr(win, "_open_input_desktop", returns(1234))
    monkeypatch.setattr(win, "_get_object_info", returns(False))
    monkeypatch.setattr(win, "_close_desktop", collect(closed))
    assert win._input_desktop() is None
    assert closed == [1234]


@windows_only
@pytest.mark.parametrize("cause", ["no-handle", "no-name"])
def test_own_desktop_unread(monkeypatch: pytest.MonkeyPatch, cause: str):
    """STATE-READ-06：このプロセスのデスクトップを読めなければ None。"""
    if cause == "no-handle":
        monkeypatch.setattr(win, "_get_thread_desktop", returns(None))
    else:
        monkeypatch.setattr(win, "_get_object_info", returns(False))
    assert win._own_desktop() is None
