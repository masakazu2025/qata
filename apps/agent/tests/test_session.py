from __future__ import annotations

import sys

import pytest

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


def with_(**changes) -> SessionInfo:
    return SessionInfo(**{**UNLOCKED.__dict__, **changes})


@pytest.mark.parametrize(
    ("info", "expected"),
    [
        (UNLOCKED, ScreenState.AVAILABLE),
        # ロック中：セッションの印か、入力のデスクトップのどちらかで分かる
        (with_(session_flags=WTS_SESSIONSTATE_LOCK), ScreenState.LOCKED),
        (with_(input_desktop="Winlogon"), ScreenState.LOCKED),
        (
            with_(session_flags=WTS_SESSIONSTATE_LOCK, input_desktop=None),
            ScreenState.LOCKED,
        ),
        # 入力のデスクトップを開けなかっただけなら、撮れる側に倒す
        (with_(input_desktop=None), ScreenState.AVAILABLE),
        (
            with_(session_flags=WTS_SESSIONSTATE_UNKNOWN, input_desktop=None),
            ScreenState.AVAILABLE,
        ),
        (
            with_(session_flags=WTS_SESSIONSTATE_UNKNOWN, input_desktop="Winlogon"),
            ScreenState.LOCKED,
        ),
        # ユーザーの切り替え・リモートデスクトップの切断
        (with_(connect_state=WTS_DISCONNECTED), ScreenState.DISCONNECTED),
        # サインインしているユーザーがいない（サービスのセッションなど）
        (
            with_(user_name="", connect_state=WTS_DISCONNECTED, input_desktop=None),
            ScreenState.LOGGED_OFF,
        ),
        # 読めなかった値は、撮れる側に倒す
        (SessionInfo(), ScreenState.AVAILABLE),
        (
            with_(user_name=None, connect_state=None, session_flags=None),
            ScreenState.AVAILABLE,
        ),
        (with_(session_flags=WTS_SESSIONSTATE_UNKNOWN), ScreenState.AVAILABLE),
        (with_(own_desktop=None, input_desktop=None), ScreenState.AVAILABLE),
    ],
)
def test_classify(info, expected):
    assert classify(info) is expected


@pytest.mark.skipif(sys.platform == "win32", reason="Windows でないとき")
def test_not_windows_is_available():
    assert screen_state() is ScreenState.AVAILABLE


@pytest.mark.skipif(sys.platform != "win32", reason="Windows のセッションを調べる")
def test_real_session_is_available():
    # テストはロックしていないデスクトップで回す
    assert screen_state() is ScreenState.AVAILABLE


@pytest.mark.skipif(sys.platform != "win32", reason="Windows のセッションを調べる")
def test_real_session_info_is_read():
    from qata_agent.session import _read_session_info  # type: ignore[attr-defined]

    info = _read_session_info()
    assert info.user_name
    assert info.connect_state == WTS_ACTIVE
    assert info.own_desktop == info.input_desktop
