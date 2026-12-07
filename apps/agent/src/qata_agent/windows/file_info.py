"""ファイルの情報を、読むだけで開いて取る。FileInfoPort の Windows の実装。

docs/design/file.md。read_head と同じ共有で開き、待たない。
"""

from __future__ import annotations

import ctypes
import hashlib
from ctypes import wintypes

from ..core.files import FileStat
from ..core.pe_version import ReadAt, fixed_version
from .files import (
    CHUNK,
    FILE_ATTRIBUTE_NORMAL,
    GENERIC_READ,
    OPEN_EXISTING,
    SHARE_ALL,
    extended_path,
    kernel32,
    open_error,
)


class WindowsFileInfo:
    def stat(self, path: str, with_hash: bool) -> FileStat:
        k = kernel32()
        k.GetFileInformationByHandle.argtypes = (wintypes.HANDLE, wintypes.LPVOID)
        k.SetFilePointerEx.argtypes = (
            wintypes.HANDLE,
            ctypes.c_longlong,
            wintypes.LPVOID,
            wintypes.DWORD,
        )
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
            info = _ByHandleFileInformation()
            if not k.GetFileInformationByHandle(handle, ctypes.byref(info)):
                raise open_error(k, "", ctypes.get_last_error())
            digest = _sha256(k, handle) if with_hash else None
            version = fixed_version(_reader(k, handle))  # 同じハンドルから読む
        finally:
            k.CloseHandle(handle)
        return FileStat(
            size=(info.size_high << 32) | info.size_low,
            created=_filetime(info.created),
            modified=_filetime(info.modified),
            version=version,
            sha256=digest,
        )


class _ByHandleFileInformation(ctypes.Structure):
    _fields_ = (
        ("attributes", wintypes.DWORD),
        ("created", wintypes.FILETIME),
        ("accessed", wintypes.FILETIME),
        ("modified", wintypes.FILETIME),
        ("volume_serial", wintypes.DWORD),
        ("size_high", wintypes.DWORD),
        ("size_low", wintypes.DWORD),
        ("links", wintypes.DWORD),
        ("index_high", wintypes.DWORD),
        ("index_low", wintypes.DWORD),
    )


def _filetime(value: wintypes.FILETIME) -> int:
    return (value.dwHighDateTime << 32) | value.dwLowDateTime


def _sha256(k: ctypes.WinDLL, handle: int) -> str:
    digest = hashlib.sha256()
    buffer = ctypes.create_string_buffer(CHUNK)
    read = wintypes.DWORD(0)
    while True:
        if not k.ReadFile(handle, buffer, CHUNK, ctypes.byref(read), None):
            raise open_error(k, "", ctypes.get_last_error())
        if read.value == 0:
            return digest.hexdigest()
        digest.update(buffer.raw[: read.value])


def _reader(k: ctypes.WinDLL, handle: int) -> ReadAt:
    """開いたハンドルの、指定の位置から読む関数。読めた分だけ返す。"""

    def read_at(offset: int, size: int) -> bytes:
        if size <= 0:
            return b""
        if not k.SetFilePointerEx(handle, ctypes.c_longlong(offset), None, 0):
            raise open_error(k, "", ctypes.get_last_error())
        buffer = ctypes.create_string_buffer(size)
        read = wintypes.DWORD(0)
        if not k.ReadFile(handle, buffer, size, ctypes.byref(read), None):
            raise open_error(k, "", ctypes.get_last_error())
        return buffer.raw[: read.value]

    return read_at
