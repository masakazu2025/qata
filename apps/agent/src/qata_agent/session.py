"""このプロセスの画面が、いま撮れる状態か（ロック中・ログオフ中でないか）を調べる。

見分け方の理由は docs/adr/0005-locked-screen.md。
"""

from __future__ import annotations

import ctypes
import sys
from dataclasses import dataclass
from enum import Enum


class ScreenState(Enum):
    AVAILABLE = "available"
    """撮れる。"""
    LOCKED = "locked"
    """ロック画面・サインイン画面など、別の画面が出ている。"""
    DISCONNECTED = "disconnected"
    """このセッションが画面に出ていない（ユーザーの切り替え・リモートデスクトップの切断など）。"""
    LOGGED_OFF = "logged_off"
    """このセッションにサインインしているユーザーがいない。"""


# WTS_CONNECTSTATE_CLASS の WTSActive
WTS_ACTIVE = 0
# WTSINFOEX_LEVEL1 の SessionFlags
WTS_SESSIONSTATE_LOCK = 0


@dataclass(frozen=True)
class SessionInfo:
    """Windows から読んだ、判断に使う値。読めなかったものは None。"""

    user_name: str | None = None
    connect_state: int | None = None
    session_flags: int | None = None
    input_desktop: str | None = None
    """いまキーボードとマウスを受けているデスクトップの名前。開けなかったら None。"""
    own_desktop: str | None = None
    """このプロセスのデスクトップの名前。"""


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
    return classify(_read_session_info())


if sys.platform == "win32":
    from ctypes import wintypes

    _WTS_CURRENT_SERVER_HANDLE = None
    _WTS_CURRENT_SESSION = 0xFFFFFFFF
    _WTS_SESSION_INFO_EX = 25  # WTS_INFO_CLASS の WTSSessionInfoEx
    _UOI_NAME = 2
    _DESKTOP_READOBJECTS = 0x0001

    # 構造体の名前は、Windows の WTSINFOEX_LEVEL1_W・WTSINFOEX_LEVEL_W・WTSINFOEXW
    class _WtsInfoExLevel1W(ctypes.Structure):
        _fields_ = [
            ("SessionId", wintypes.ULONG),
            ("SessionState", ctypes.c_int),
            ("SessionFlags", wintypes.LONG),
            ("WinStationName", wintypes.WCHAR * 33),
            ("UserName", wintypes.WCHAR * 21),
            ("DomainName", wintypes.WCHAR * 18),
            ("LogonTime", wintypes.LARGE_INTEGER),
            ("ConnectTime", wintypes.LARGE_INTEGER),
            ("DisconnectTime", wintypes.LARGE_INTEGER),
            ("LastInputTime", wintypes.LARGE_INTEGER),
            ("CurrentTime", wintypes.LARGE_INTEGER),
            ("IncomingBytes", wintypes.DWORD),
            ("OutgoingBytes", wintypes.DWORD),
            ("IncomingFrames", wintypes.DWORD),
            ("OutgoingFrames", wintypes.DWORD),
            ("IncomingCompressedBytes", wintypes.DWORD),
            ("OutgoingCompressedBytes", wintypes.DWORD),
        ]

    class _WtsInfoExLevelW(ctypes.Union):
        _fields_ = [("WTSInfoExLevel1", _WtsInfoExLevel1W)]

    class _WtsInfoExW(ctypes.Structure):
        _fields_ = [("Level", wintypes.DWORD), ("Data", _WtsInfoExLevelW)]

    _wtsapi32 = ctypes.WinDLL("wtsapi32", use_last_error=True)
    _user32 = ctypes.WinDLL("user32", use_last_error=True)
    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    _query = _wtsapi32.WTSQuerySessionInformationW
    _query.restype = wintypes.BOOL
    _query.argtypes = [
        wintypes.HANDLE,
        wintypes.DWORD,
        ctypes.c_int,
        ctypes.POINTER(ctypes.c_void_p),
        ctypes.POINTER(wintypes.DWORD),
    ]
    _free = _wtsapi32.WTSFreeMemory
    _free.restype = None
    _free.argtypes = [ctypes.c_void_p]

    _open_input_desktop = _user32.OpenInputDesktop
    _open_input_desktop.restype = wintypes.HANDLE
    _open_input_desktop.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    _close_desktop = _user32.CloseDesktop
    _close_desktop.restype = wintypes.BOOL
    _close_desktop.argtypes = [wintypes.HANDLE]
    _get_thread_desktop = _user32.GetThreadDesktop
    _get_thread_desktop.restype = wintypes.HANDLE
    _get_thread_desktop.argtypes = [wintypes.DWORD]
    _get_object_info = _user32.GetUserObjectInformationW
    _get_object_info.restype = wintypes.BOOL
    _get_object_info.argtypes = [
        wintypes.HANDLE,
        ctypes.c_int,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
    ]
    _current_thread_id = _kernel32.GetCurrentThreadId
    _current_thread_id.restype = wintypes.DWORD
    _current_thread_id.argtypes = []

    def _read_session() -> tuple[str, int, int] | None:
        buffer = ctypes.c_void_p()
        size = wintypes.DWORD()
        if not _query(
            _WTS_CURRENT_SERVER_HANDLE,
            _WTS_CURRENT_SESSION,
            _WTS_SESSION_INFO_EX,
            ctypes.byref(buffer),
            ctypes.byref(size),
        ):
            return None
        try:
            info = ctypes.cast(buffer, ctypes.POINTER(_WtsInfoExW)).contents
            if info.Level != 1:
                return None
            level1 = info.Data.WTSInfoExLevel1
            return level1.UserName, level1.SessionState, level1.SessionFlags
        finally:
            _free(buffer)

    def _desktop_name(handle: int) -> str | None:
        name = ctypes.create_unicode_buffer(256)
        needed = wintypes.DWORD()
        if not _get_object_info(
            handle, _UOI_NAME, name, ctypes.sizeof(name), ctypes.byref(needed)
        ):
            return None
        return name.value

    def _input_desktop() -> str | None:
        handle = _open_input_desktop(0, False, _DESKTOP_READOBJECTS)
        if not handle:
            return None  # ロック中は、ふつうのユーザーからは開けない
        try:
            return _desktop_name(handle)
        finally:
            _close_desktop(handle)

    def _own_desktop() -> str | None:
        handle = _get_thread_desktop(_current_thread_id())  # 閉じなくてよい
        return _desktop_name(handle) if handle else None

    def _read_session_info() -> SessionInfo:
        session = _read_session()
        user_name, connect_state, session_flags = session or (None, None, None)
        return SessionInfo(
            user_name=user_name,
            connect_state=connect_state,
            session_flags=session_flags,
            input_desktop=_input_desktop(),
            own_desktop=_own_desktop(),
        )
