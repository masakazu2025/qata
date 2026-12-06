"""画面の状態の見分け（docs/design/screen-state.md）と、画面を扱う部品の形。"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Protocol

# WTS_CONNECTSTATE_CLASS の WTSActive
WTS_ACTIVE = 0
# WTSINFOEX_LEVEL1 の SessionFlags
WTS_SESSIONSTATE_LOCK = 0


class ScreenState(Enum):
    AVAILABLE = "available"
    LOCKED = "locked"
    DISCONNECTED = "disconnected"
    LOGGED_OFF = "logged_off"


# 使えない状態ごとの detail の文
REASONS: dict[ScreenState, str] = {
    ScreenState.LOCKED: (
        "画面がロックされている（ロック画面・サインイン画面などが出ている）"
    ),
    ScreenState.DISCONNECTED: (
        "このセッションが画面に出ていない"
        "（ユーザーの切り替え・リモートデスクトップの切断など）"
    ),
    ScreenState.LOGGED_OFF: (
        "ログオフしている（このセッションにサインインしているユーザーがいない）"
    ),
}


@dataclass(frozen=True)
class SessionInfo:
    """Windows から読んだ値。読めなかったものは None。"""

    user_name: str | None = None
    connect_state: int | None = None
    session_flags: int | None = None
    input_desktop: str | None = None
    own_desktop: str | None = None


def classify(info: SessionInfo) -> ScreenState:
    """読んだ値から状態を決める。読めなかった値は、使える側に倒す。"""
    if info.user_name == "":  # STATE-COMB-01
        return ScreenState.LOGGED_OFF
    if (
        info.connect_state is not None and info.connect_state != WTS_ACTIVE
    ):  # STATE-COMB-02
        return ScreenState.DISCONNECTED
    if info.session_flags == WTS_SESSIONSTATE_LOCK:  # STATE-COMB-03
        return ScreenState.LOCKED
    if (
        info.own_desktop is not None
        and info.input_desktop is not None
        and info.input_desktop != info.own_desktop
    ):  # STATE-COMB-04
        return ScreenState.LOCKED
    return ScreenState.AVAILABLE  # STATE-COMB-05〜08


class ScreenPort(Protocol):
    """画面を扱う Windows の部品。機能のテストでは差し替える。"""

    def read_state(self) -> ScreenState: ...

    def capture_png(self) -> bytes: ...
