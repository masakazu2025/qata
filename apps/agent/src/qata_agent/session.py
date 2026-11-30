"""このプロセスの画面が、いま撮れる状態か（ロック中・ログオフ中でないか）を見分ける。

Windows から値を読むのは windows/session.py。
見分け方の理由は docs/adr/0005-locked-screen.md。
"""

from __future__ import annotations

import sys
from enum import Enum

from .windows import session as win_session
from .windows.session import WTS_ACTIVE, WTS_SESSIONSTATE_LOCK, SessionInfo


class ScreenState(Enum):
    AVAILABLE = "available"
    """撮れる。"""
    LOCKED = "locked"
    """ロック画面・サインイン画面など、別の画面が出ている。"""
    DISCONNECTED = "disconnected"
    """このセッションが画面に出ていない（ユーザーの切り替え・リモートデスクトップの切断など）。"""
    LOGGED_OFF = "logged_off"
    """このセッションにサインインしているユーザーがいない。"""


# 撮れない・押せない状態ごとの detail の文。ロック中・ログオフ中なのが分かるようにする
REASONS: dict[ScreenState, str] = {
    ScreenState.LOCKED: (
        "画面がロックされている（ロック画面・サインイン画面などが出ている）"
    ),
    ScreenState.DISCONNECTED: (
        "このセッションが画面に出ていない"
        "（ユーザーの切り替えでサインイン画面が出ている、リモートデスクトップが切れているなど）"
    ),
    ScreenState.LOGGED_OFF: (
        "ログオフしている（このセッションにサインインしているユーザーがいない）"
    ),
}


def classify(info: SessionInfo) -> ScreenState:
    """読んだ値から、撮れる状態かを決める。読めなかった値は、撮れる側に倒す。"""
    if info.user_name is not None and info.user_name == "":
        return ScreenState.LOGGED_OFF
    if info.connect_state is not None and info.connect_state != WTS_ACTIVE:
        return ScreenState.DISCONNECTED
    if info.session_flags == WTS_SESSIONSTATE_LOCK:
        return ScreenState.LOCKED
    # ロック中は、入力のデスクトップが Winlogon になる。開けなかっただけのとき
    # （対話でないウィンドウステーション・デスクトップの ACL など）は、撮れる側に倒す
    if (
        info.own_desktop is not None
        and info.input_desktop is not None
        and info.input_desktop != info.own_desktop
    ):
        return ScreenState.LOCKED
    return ScreenState.AVAILABLE


def screen_state() -> ScreenState:
    """いまの状態を調べる。Windows でなければ、調べずに撮れるとする。"""
    if sys.platform != "win32":
        return ScreenState.AVAILABLE
    return classify(win_session.read_session_info())
