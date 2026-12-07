"""ファイルを読むだけで開く。FilePort の Windows の実装（CreateFileW・ReadFile）。

docs/design/file.md。ほかのプロセスの読み・書き・削除を妨げない共有で開き、待たない。
"""

from __future__ import annotations

import ctypes
import ntpath
from ctypes import wintypes

GENERIC_READ = 0x80000000
SHARE_ALL = 0x1 | 0x2 | 0x4  # READ | WRITE | DELETE
OPEN_EXISTING = 3
FILE_ATTRIBUTE_NORMAL = 0x80
_FILE_ATTRIBUTE_DIRECTORY = 0x10
_INVALID_ATTRIBUTES = 0xFFFFFFFF

_NOT_FOUND = {2, 3, 123}  # ファイルがない・道がない・名前に使えない文字
_DENIED = {5, 32, 33}  # 権限がない・共有違反・ロック違反
CHUNK = 1024 * 1024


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
    k.CreateFileW.restype = wintypes.HANDLE
    k.CreateFileW.argtypes = (
        wintypes.LPCWSTR,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.LPVOID,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.HANDLE,
    )
    k.ReadFile.argtypes = (
        wintypes.HANDLE,
        wintypes.LPVOID,
        wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD),
        wintypes.LPVOID,
    )
    k.CloseHandle.argtypes = (wintypes.HANDLE,)
    k.GetFileAttributesW.restype = wintypes.DWORD
    k.GetFileAttributesW.argtypes = (wintypes.LPCWSTR,)
    return k


class WindowsFiles:
    def read_head(self, path: str, limit: int) -> bytes:
        k = kernel32()
        full = extended_path(path)
        handle = k.CreateFileW(
            full,
            GENERIC_READ,
            SHARE_ALL,
            None,
            OPEN_EXISTING,
            FILE_ATTRIBUTE_NORMAL,
            None,
        )
        if handle is None or handle == wintypes.HANDLE(-1).value:
            raise open_error(k, full, ctypes.get_last_error())
        try:
            return _read_all(k, handle, limit)
        finally:
            k.CloseHandle(handle)


def _read_all(k: ctypes.WinDLL, handle: int, limit: int) -> bytes:
    parts: list[bytes] = []
    total = 0
    while total < limit:
        size = min(CHUNK, limit - total)
        buffer = ctypes.create_string_buffer(size)
        read = wintypes.DWORD(0)
        if not k.ReadFile(handle, buffer, size, ctypes.byref(read), None):
            code = ctypes.get_last_error()
            raise open_error(k, "", code)
        if read.value == 0:
            break
        parts.append(buffer.raw[: read.value])
        total += read.value
    return b"".join(parts)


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
