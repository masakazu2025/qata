"""キーを一つ押して、すぐ離す。docs/design/key-press.md（KEY-COMB・KEY-SEND）。

送り方の理由は docs/adr/0013-key-scan-codes.md。
"""

from __future__ import annotations

import ctypes
import logging
import sys

from ..problem import AgentError, Code
from ..runner import Wording
from ..session import REASONS, ScreenState, screen_state
from .keys import SCAN_CODES, ScanCode

logger = logging.getLogger(__name__)

PREFIX = "キーを押せなかった: "

# qata-server が qata-agent を待つ時間（15 秒）より短くする（KEY-RANGE-02）
PRESS_TIMEOUT = 5.0

# 押す入力と離す入力（KEY-RANGE-03）
EVENTS = 2


class InputError(AgentError):
    """押した入力が届かない状態か、Windows が入力を受け付けなかった。"""

    code = Code.INPUT_FAILED


# 押す処理を上限まで待つときの文（KEY-WAIT）
WORDING = Wording(
    error=InputError,
    timed_out=PREFIX
    + "押す処理が {timeout} 秒のうちに終わらなかった（あとで押されることがある）",
    still_running=PREFIX
    + "前に押し始めた処理が、{timeout} 秒を過ぎてもまだ終わっていない",
    late="上限を過ぎた押す処理",
    succeeded="キーを押した",
    thread="qata-input",
)


def ensure_deliverable(prefix: str = PREFIX) -> None:
    """入力が届かない状態（ロック中・ログオフ中など）なら InputError にする。

    prefix は detail の頭（操作ごとの「〜できなかった: 」）。
    調べる処理が失敗したときは、ログに残して送る側に倒す（KEY-COMB-03・TAP-COMB-03）。
    """
    try:
        state = screen_state()
    except Exception:
        logger.warning("画面の状態を調べられなかったので、送ってみる", exc_info=True)
        return
    if state is not ScreenState.AVAILABLE:  # KEY-COMB-01・TAP-COMB-01
        raise InputError(prefix + REASONS[state])


def press_key(name: str) -> None:
    """名前で指したキーを一つ押して、すぐ離す。名前は SCAN_CODES のキーだけ。"""
    scan = SCAN_CODES[name]
    ensure_deliverable()
    accepted, error = send_input([(scan, False), (scan, True)])
    if accepted == EVENTS:  # KEY-COMB-02
        return
    if accepted == 1:  # KEY-COMB-05・06：押したままにしない
        _release(scan)
    raise InputError(  # KEY-COMB-04〜06
        f"{PREFIX}Windows が入力を受け付けなかった"
        f"（送った {EVENTS} 件のうち {accepted} 件。エラー {error}）"
    )


def send_input(events: list[tuple[ScanCode, bool]]) -> tuple[int, int]:
    """キーの入力（スキャンコードと、離すか）を順に送る。

    受け付けた数と、Windows のエラーの番号を返す。
    """
    if sys.platform != "win32":  # KEY-COMB-07
        raise InputError(PREFIX + "Windows でないので、キーを送れない")
    try:
        return _send_windows(events)
    except Exception as e:  # KEY-COMB-08：ctypes の引数の誤り・OSError など
        # 渡すのは決まったスキャンコードだけなので、例外の文に秘密は入らない
        raise InputError(
            f"{PREFIX}キーを送る呼び出しが失敗した（{type(e).__name__}: {e}）"
        ) from e


def _release(scan: ScanCode) -> None:
    try:
        accepted, _ = send_input([(scan, True)])
    except InputError:  # KEY-COMB-09：離し直しの失敗は、押せなかったことに含める
        accepted = 0
    if accepted != 1:  # KEY-COMB-06・09
        logger.warning(
            "キーを離す入力も Windows が受け付けなかった。"
            "キーが押されたままのことがある"
        )


if sys.platform == "win32":
    from ctypes import wintypes

    _INPUT_KEYBOARD = 1
    _KEYEVENTF_EXTENDEDKEY = 0x0001
    _KEYEVENTF_KEYUP = 0x0002
    _KEYEVENTF_SCANCODE = 0x0008

    # 構造体の名前は、Windows の MOUSEINPUT・KEYBDINPUT・HARDWAREINPUT・INPUT。
    # INPUT の大きさは、いちばん大きい MOUSEINPUT で決まるので、三つとも並べる
    class _MouseInput(ctypes.Structure):
        _fields_ = [
            ("dx", wintypes.LONG),
            ("dy", wintypes.LONG),
            ("mouseData", wintypes.DWORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ctypes.c_size_t),
        ]

    class _KeybdInput(ctypes.Structure):
        _fields_ = [
            ("wVk", wintypes.WORD),
            ("wScan", wintypes.WORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ctypes.c_size_t),
        ]

    class _HardwareInput(ctypes.Structure):
        _fields_ = [
            ("uMsg", wintypes.DWORD),
            ("wParamL", wintypes.WORD),
            ("wParamH", wintypes.WORD),
        ]

    class _InputUnion(ctypes.Union):
        _fields_ = [("mi", _MouseInput), ("ki", _KeybdInput), ("hi", _HardwareInput)]

    class _Input(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("u", _InputUnion)]

    _user32 = ctypes.WinDLL("user32", use_last_error=True)
    _send_input = _user32.SendInput
    _send_input.restype = wintypes.UINT
    _send_input.argtypes = [wintypes.UINT, ctypes.POINTER(_Input), ctypes.c_int]

    def _key_input(scan: ScanCode, up: bool) -> _Input:
        flags = _KEYEVENTF_SCANCODE
        if scan.extended:
            flags |= _KEYEVENTF_EXTENDEDKEY
        if up:
            flags |= _KEYEVENTF_KEYUP
        event = _Input(type=_INPUT_KEYBOARD)
        event.u.ki = _KeybdInput(wVk=0, wScan=scan.code, dwFlags=flags)
        return event

    def _send_windows(events: list[tuple[ScanCode, bool]]) -> tuple[int, int]:
        inputs = (_Input * len(events))(*(_key_input(s, up) for s, up in events))
        ctypes.set_last_error(0)
        accepted = _send_input(len(events), inputs, ctypes.sizeof(_Input))
        return accepted, ctypes.get_last_error()
