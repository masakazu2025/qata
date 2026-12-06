"""画面の状態と、画面を扱う部品の形。状態の見分けは windows/screen_state.py。"""

from __future__ import annotations

from enum import Enum
from typing import Protocol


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


class ScreenPort(Protocol):
    """画面を扱う Windows の部品。機能のテストでは差し替える。"""

    def read_state(self) -> ScreenState: ...

    def capture_png(self) -> bytes: ...
