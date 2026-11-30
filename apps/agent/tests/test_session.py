"""画面の状態の見分け。docs/design/screen-state.md（STATE-COMB・STATE-READ）。"""

from __future__ import annotations

import dataclasses
import sys
from typing import Any

import pytest

from qata_agent import session
from qata_agent.session import ScreenState, classify, screen_state
from qata_agent.windows import session as win_session
from qata_agent.windows.session import (
    WTS_ACTIVE,
    WTS_SESSIONSTATE_LOCK,
    SessionInfo,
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

windows_only = pytest.mark.skipif(
    sys.platform != "win32", reason="Windows のセッションを調べる"
)


def with_(**changes: Any) -> SessionInfo:
    return dataclasses.replace(UNLOCKED, **changes)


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
    monkeypatch.setattr(win_session, "read_session_info", read, raising=False)
    assert screen_state() is ScreenState.AVAILABLE


@pytest.mark.real_screen
@windows_only
def test_real_session_is_available():
    """STATE-READ-01：本物のセッション。テストはロックしていないデスクトップで回す。"""
    assert screen_state() is ScreenState.AVAILABLE
