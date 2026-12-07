"""ファイルを書く。FileWritePort の Windows の実装（一時ファイルと ReplaceFileW）。

docs/design/write.md。同じフォルダの一時ファイルに書き切ってから置き換えるので、
ほかのプロセスに書きかけの中身を見せず、途中で失敗しても元のファイルを壊さない。
"""

from __future__ import annotations

import contextlib
import ctypes
import ntpath
import os
import uuid
from ctypes import wintypes

from .files import extended_path, kernel32, open_error

_ATTR_DIRECTORY = 0x10
_INVALID_ATTRIBUTES = 0xFFFFFFFF
_NOT_A_DIRECTORY = 267  # 親がフォルダでない
_REPLACE_IGNORE_MERGE_ERRORS = 0x2
_MOVEFILE_REPLACE_EXISTING = 0x1


_UNABLE_TO_MOVE_REPLACEMENT_2 = 1177


class _KeepTempError(OSError):
    """元が移ったまま戻せない。新しい中身を失わないよう、一時ファイルを残す。"""


class WindowsFileWriter:
    def write(self, path: str, data: bytes) -> None:
        k = _kernel32_write()
        full = extended_path(path)
        attributes = k.GetFileAttributesW(full)
        exists = attributes != _INVALID_ATTRIBUTES
        if exists and attributes & _ATTR_DIRECTORY:  # WRITE-SEQ-03
            raise IsADirectoryError(21, "is a directory")
        parent, name = ntpath.split(full)
        temp = ntpath.join(parent, f".{name[:50]}.{uuid.uuid4().hex}.tmp")
        try:
            _write_temp(temp, data)  # WRITE-SEQ-02。親がなければここで FileNotFound
            if exists:  # WRITE-SEQ-04。元の属性とアクセス権を保つ
                done = k.ReplaceFileW(
                    full, temp, None, _REPLACE_IGNORE_MERGE_ERRORS, None, None
                )
            else:
                done = k.MoveFileExW(temp, full, _MOVEFILE_REPLACE_EXISTING)
            if not done:
                code = ctypes.get_last_error()
                if code == _UNABLE_TO_MOVE_REPLACEMENT_2:
                    # 元は別の名前に移ったあと。新しい中身を消さず、移し直す
                    if k.MoveFileExW(temp, full, _MOVEFILE_REPLACE_EXISTING):
                        return
                    raise _KeepTempError(code, "replace failed; kept temp")
                raise _error(k, code)
        except _KeepTempError:
            raise
        except BaseException:
            _remove(temp)  # WRITE-SEQ-06。一時ファイルを残さない
            raise


def _write_temp(temp: str, data: bytes) -> None:
    try:
        with open(temp, "xb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
    except NotADirectoryError as e:
        raise FileNotFoundError(_NOT_A_DIRECTORY, "no parent") from e


def _remove(temp: str) -> None:
    # 作れなかった・もうない。元の失敗を隠さない
    with contextlib.suppress(OSError):
        os.remove(temp)


def _error(k: ctypes.WinDLL, code: int) -> OSError:
    if code == _NOT_A_DIRECTORY:
        return FileNotFoundError(code, "no parent")
    return open_error(k, "", code)


def _kernel32_write() -> ctypes.WinDLL:
    k = kernel32()
    k.ReplaceFileW.restype = wintypes.BOOL
    k.ReplaceFileW.argtypes = (
        wintypes.LPCWSTR,
        wintypes.LPCWSTR,
        wintypes.LPCWSTR,
        wintypes.DWORD,
        wintypes.LPVOID,
        wintypes.LPVOID,
    )
    k.MoveFileExW.restype = wintypes.BOOL
    k.MoveFileExW.argtypes = (wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD)
    k.GetFileAttributesW.restype = wintypes.DWORD
    return k
