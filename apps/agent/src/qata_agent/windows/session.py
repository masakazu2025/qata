"""このプロセスのセッションとデスクトップを Windows に問い合わせて読み、状態を見分ける。

値から状態を決めるのは screen_state.py。
"""

from __future__ import annotations

import ctypes
import logging
import sys

from .screen_state import SessionInfo

logger = logging.getLogger(__name__)

if sys.platform == "win32":
    from ctypes import wintypes

    _WTS_CURRENT_SESSION = 0xFFFFFFFF
    _WTS_SESSION_INFO_EX = 25  # WTS_INFO_CLASS の WTSSessionInfoEx
    _UOI_NAME = 2
    _DESKTOP_READOBJECTS = 0x0001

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
            None,
            _WTS_CURRENT_SESSION,
            _WTS_SESSION_INFO_EX,
            ctypes.byref(buffer),
            ctypes.byref(size),
        ):
            logger.warning(
                "WTSQuerySessionInformationW が失敗した（エラー %d）。"
                "セッションの値は読めなかったとして続ける",
                ctypes.get_last_error(),
            )
            return None
        try:
            info = ctypes.cast(buffer, ctypes.POINTER(_WtsInfoExW)).contents
            if info.Level != 1:
                logger.warning(
                    "WTSSessionInfoEx の Level が 1 でない（%d）。"
                    "セッションの値は読めなかったとして続ける",
                    info.Level,
                )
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
            logger.warning(
                "GetUserObjectInformationW が失敗した（エラー %d）。"
                "デスクトップの名前は読めなかったとして続ける",
                ctypes.get_last_error(),
            )
            return None
        return name.value

    def _input_desktop() -> str | None:
        handle = _open_input_desktop(0, False, _DESKTOP_READOBJECTS)
        if not handle:
            # ロック中のほか、対話でないウィンドウステーションなどでも開けない
            logger.debug(
                "OpenInputDesktop が開けなかった（エラー %d）", ctypes.get_last_error()
            )
            return None
        try:
            return _desktop_name(handle)
        finally:
            _close_desktop(handle)

    def _own_desktop() -> str | None:
        handle = _get_thread_desktop(_current_thread_id())  # 閉じなくてよい
        return _desktop_name(handle) if handle else None

    def read_session_info() -> SessionInfo:
        user_name, connect_state, session_flags = _read_session() or (None, None, None)
        return SessionInfo(
            user_name=user_name,
            connect_state=connect_state,
            session_flags=session_flags,
            input_desktop=_input_desktop(),
            own_desktop=_own_desktop(),
        )

else:

    def read_session_info() -> SessionInfo:
        return SessionInfo()
