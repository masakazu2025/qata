"""file_write.py が使う、拡張長パスの形・kernel32 の宣言・エラーの対応。"""

from __future__ import annotations

import ctypes
import ntpath
from ctypes import wintypes

_FILE_ATTRIBUTE_DIRECTORY = 0x10
_INVALID_ATTRIBUTES = 0xFFFFFFFF

_NOT_FOUND = {2, 3, 123}  # ファイルがない・道がない・名前に使えない文字
_DENIED = {5, 32, 33}  # 権限がない・共有違反・ロック違反


def extended_path(path: str) -> str:
    """260 文字を超えても開ける拡張長パスの形にする。/ は直し、親の参照は畳む。"""
    path = ntpath.normpath(path)
    if path.startswith("\\\\?\\"):
        return path
    if path.startswith("\\\\"):
        return "\\\\?\\UNC\\" + path[2:]
    return "\\\\?\\" + path


def kernel32() -> ctypes.WinDLL:
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.GetFileAttributesW.restype = wintypes.DWORD
    k.GetFileAttributesW.argtypes = (wintypes.LPCWSTR,)
    return k


def open_error(k: ctypes.WinDLL, full: str, code: int) -> OSError:
    if code in _NOT_FOUND:
        return FileNotFoundError(code, "not found")
    if code in _DENIED:
        # フォルダを開くと権限がないと返るので、フォルダなら「ない」にする
        if full:
            attributes = k.GetFileAttributesW(full)
            if (
                attributes != _INVALID_ATTRIBUTES
                and attributes & _FILE_ATTRIBUTE_DIRECTORY
            ):
                return FileNotFoundError(code, "directory")
        return PermissionError(code, "denied")
    return OSError(code, "read failed")
