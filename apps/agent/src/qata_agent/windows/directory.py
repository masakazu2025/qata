"""フォルダの中を一覧する。DirectoryPort の Windows の実装（FindFirstFileExW）。

docs/design/directory.md。リンクはたどらず、リンクそのものを返す。
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes

from ..core.files import DirEntry
from .files import extended_path, kernel32, open_error

_ATTR_DIRECTORY = 0x10
_ATTR_REPARSE_POINT = 0x400
_INVALID_ATTRIBUTES = 0xFFFFFFFF
_LINK_TAGS = {0xA000000C, 0xA0000003}  # シンボリックリンク・ジャンクション
_NOT_FOUND = {2, 3, 123, 267}  # ない・道がない・名前に使えない文字・フォルダでない
_NO_MORE_FILES = 18
_ERROR_FILE_NOT_FOUND = 2
_FIND_EX_INFO_BASIC = 1
_FIND_EX_LARGE_FETCH = 2


class WindowsDirectory:
    def scan(self, path: str) -> list[DirEntry]:
        k = _kernel32_find()
        full = extended_path(path)
        attributes = k.GetFileAttributesW(full)
        if attributes == _INVALID_ATTRIBUTES:
            raise _error(k, ctypes.get_last_error())
        if not attributes & _ATTR_DIRECTORY:
            raise FileNotFoundError(267, "not a directory")
        data = wintypes.WIN32_FIND_DATAW()
        pattern = full.rstrip("\\") + "\\*"
        handle = k.FindFirstFileExW(
            pattern,
            _FIND_EX_INFO_BASIC,
            ctypes.byref(data),
            0,
            None,
            _FIND_EX_LARGE_FETCH,
        )
        if handle is None or handle == wintypes.HANDLE(-1).value:
            code = ctypes.get_last_error()
            if code == _ERROR_FILE_NOT_FOUND:
                # 中身が一つもないドライブのルートは . と .. も返らない。フォルダと
                # 分かっているので、空として返す
                return []
            raise _error(k, code)
        entries: list[DirEntry] = []
        try:
            while True:
                if data.cFileName not in (".", ".."):
                    entries.append(_entry(data))
                if not k.FindNextFileW(handle, ctypes.byref(data)):
                    code = ctypes.get_last_error()
                    if code == _NO_MORE_FILES:
                        return entries
                    raise _error(k, code)
        finally:
            k.FindClose(handle)


def _entry(data: wintypes.WIN32_FIND_DATAW) -> DirEntry:
    attributes = data.dwFileAttributes
    modified = (data.ftLastWriteTime.dwHighDateTime << 32) | (
        data.ftLastWriteTime.dwLowDateTime
    )
    if attributes & _ATTR_REPARSE_POINT and data.dwReserved0 in _LINK_TAGS:
        return DirEntry(data.cFileName, "link", None, modified)
    if attributes & _ATTR_DIRECTORY:
        return DirEntry(data.cFileName, "directory", None, modified)
    size = (data.nFileSizeHigh << 32) | data.nFileSizeLow
    return DirEntry(data.cFileName, "file", size, modified)


def _error(k: ctypes.WinDLL, code: int) -> OSError:
    if code in _NOT_FOUND:
        return FileNotFoundError(code, "not found")
    return open_error(k, "", code)


def _kernel32_find() -> ctypes.WinDLL:
    k = kernel32()
    k.FindFirstFileExW.restype = wintypes.HANDLE
    k.FindFirstFileExW.argtypes = (
        wintypes.LPCWSTR,
        ctypes.c_int,
        wintypes.LPVOID,
        ctypes.c_int,
        wintypes.LPVOID,
        wintypes.DWORD,
    )
    k.FindNextFileW.argtypes = (wintypes.HANDLE, wintypes.LPVOID)
    k.FindClose.argtypes = (wintypes.HANDLE,)
    return k
