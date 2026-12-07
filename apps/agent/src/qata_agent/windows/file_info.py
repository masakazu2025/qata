"""ファイルの情報を、読むだけで開いて取る。FileInfoPort の Windows の実装。

docs/design/file.md。read_head と同じ共有で開き、待たない。
"""

from __future__ import annotations

import ctypes
import hashlib
from ctypes import wintypes

from ..core.files import FileStat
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
        finally:
            k.CloseHandle(handle)
        return FileStat(
            size=(info.size_high << 32) | info.size_low,
            created=_filetime(info.created),
            modified=_filetime(info.modified),
            version=_file_version(full),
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


def _file_version(full: str) -> str | None:
    """バージョンのリソースの数値の版（固定の 4 つの数）。なければ None。"""
    v = ctypes.WinDLL("version", use_last_error=True)
    v.GetFileVersionInfoSizeW.restype = wintypes.DWORD
    v.GetFileVersionInfoSizeW.argtypes = (
        wintypes.LPCWSTR,
        ctypes.POINTER(wintypes.DWORD),
    )
    v.GetFileVersionInfoW.argtypes = (
        wintypes.LPCWSTR,
        wintypes.DWORD,
        wintypes.DWORD,
        wintypes.LPVOID,
    )
    v.VerQueryValueW.argtypes = (
        wintypes.LPCVOID,
        wintypes.LPCWSTR,
        ctypes.POINTER(wintypes.LPVOID),
        ctypes.POINTER(wintypes.UINT),
    )
    size = v.GetFileVersionInfoSizeW(full, None)
    if size == 0:
        return None
    data = ctypes.create_string_buffer(size)
    if not v.GetFileVersionInfoW(full, 0, size, data):
        return None
    pointer = wintypes.LPVOID()
    length = wintypes.UINT(0)
    if not v.VerQueryValueW(data, "\\", ctypes.byref(pointer), ctypes.byref(length)):
        return None
    if length.value < ctypes.sizeof(_FixedFileInfo):
        return None
    fixed = _FixedFileInfo.from_address(pointer.value or 0)
    if fixed.signature != _FIXED_FILE_INFO_SIGNATURE:
        return None
    ms, ls = fixed.file_version_ms, fixed.file_version_ls
    return f"{ms >> 16}.{ms & 0xFFFF}.{ls >> 16}.{ls & 0xFFFF}"


class _FixedFileInfo(ctypes.Structure):
    _fields_ = (
        ("signature", wintypes.DWORD),
        ("struc_version", wintypes.DWORD),
        ("file_version_ms", wintypes.DWORD),
        ("file_version_ls", wintypes.DWORD),
        ("product_version_ms", wintypes.DWORD),
        ("product_version_ls", wintypes.DWORD),
        ("file_flags_mask", wintypes.DWORD),
        ("file_flags", wintypes.DWORD),
        ("file_os", wintypes.DWORD),
        ("file_type", wintypes.DWORD),
        ("file_subtype", wintypes.DWORD),
        ("file_date_ms", wintypes.DWORD),
        ("file_date_ls", wintypes.DWORD),
    )


_FIXED_FILE_INFO_SIGNATURE = 0xFEEF04BD
