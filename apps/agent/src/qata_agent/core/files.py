"""ファイルを読む部品の形。Windows の実装は windows/files.py。"""

from __future__ import annotations

from pathlib import PureWindowsPath
from typing import Protocol

from .problem import (
    FileAccessDeniedError,
    FileWriteFailedError,
    InvalidPathError,
    NoSuchDirectoryError,
    PathIsDirectoryError,
)

MAX_FILE_BYTES = 10 * 1024 * 1024


class FilePort(Protocol):
    """ファイルを読むだけで開く Windows の部品。機能のテストでは差し替える。"""

    def read_head(self, path: str, limit: int) -> bytes:
        """先頭から、最大で limit バイトを読む。

        ない・フォルダなら FileNotFoundError、権限がない・ほかのプロセスが排他で開いて
        いるなら PermissionError、ほかの理由なら OSError を投げる。待たない。
        """
        ...


class FileWritePort(Protocol):
    """ファイルを、同じフォルダの一時ファイルに書いてから置き換える Windows の部品。"""

    def write(self, path: str, data: bytes) -> None:
        """data を path に書く。すでにあれば置き換え、元の属性とアクセス権を保つ。

        親のフォルダがない（親がファイルを含む）なら FileNotFoundError、path が
        フォルダなら IsADirectoryError、権限がない・ほかのプロセスが共有を許さずに開いて
        いるなら PermissionError、ほかの理由なら OSError を投げる。
        親のフォルダは作らず、失敗したら一時ファイルを残さない。
        """
        ...


def require_absolute_path(path: str) -> None:
    """書く先の path を確かめる。NUL・絶対パスでないものは invalid_path。"""
    if "\0" in path:  # WRITE-SEQ-02。NUL で切れて別のファイルに書かないため
        raise InvalidPathError("path に NUL は使えない")
    if not PureWindowsPath(path).is_absolute():  # WRITE-SEQ-02
        raise InvalidPathError("path は絶対パスだけを受け付ける")


def write_bytes(path: str, data: bytes, writer: FileWritePort) -> None:
    """path を確かめて書く。write_file と take_screenshot の save_path が共有する。"""
    require_absolute_path(path)
    try:
        writer.write(path, data)  # WRITE-SEQ-01
    except IsADirectoryError as e:  # WRITE-SEQ-03
        raise PathIsDirectoryError("path がフォルダである") from e
    except FileNotFoundError as e:  # WRITE-SEQ-02
        raise NoSuchDirectoryError("親のフォルダがない") from e
    except PermissionError as e:  # WRITE-SEQ-05
        raise FileAccessDeniedError(
            "権限がない、またはほかのプロセスが共有を許さずに開いている"
        ) from e
    except OSError as e:  # WRITE-SEQ-06
        raise FileWriteFailedError(f"書けなかった（{type(e).__name__}）") from e
