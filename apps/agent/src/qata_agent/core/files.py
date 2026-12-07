"""ファイルを読む部品の形。Windows の実装は windows/files.py。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

MAX_FILE_BYTES = 10 * 1024 * 1024


@dataclass(frozen=True)
class FileStat:
    """ファイルの情報。時刻は FILETIME（1601 年からの 100 ナノ秒の数）のまま。"""

    size: int
    created: int
    modified: int
    version: str | None
    sha256: str | None


class FilePort(Protocol):
    """ファイルを読むだけで開く Windows の部品。機能のテストでは差し替える。"""

    def read_head(self, path: str, limit: int) -> bytes:
        """先頭から、最大で limit バイトを読む。

        ない・フォルダなら FileNotFoundError、権限がない・ほかのプロセスが排他で開いて
        いるなら PermissionError、ほかの理由なら OSError を投げる。待たない。
        """
        ...


class FileInfoPort(Protocol):
    """ファイルの情報を、読むだけで開いて取る Windows の部品。"""

    def stat(self, path: str, with_hash: bool) -> FileStat:
        """大きさ・時刻・バージョンを返す。with_hash なら SHA-256 も取る。

        read_head と同じ共有で開き、待たない。ない・フォルダ・権限・排他の例外も同じ。
        """
        ...


MAX_ENTRIES = 10000


@dataclass(frozen=True)
class DirEntry:
    """フォルダの中の一つ。type は file・directory・link。時刻は FILETIME のまま。"""

    name: str
    type: str
    size: int | None
    modified: int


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


class DirectoryPort(Protocol):
    """フォルダの中を、リンクをたどらずに読む Windows の部品。"""

    def scan(self, path: str) -> list[DirEntry]:
        """直下のものを、順不同で全部返す（. と .. は除く。隠し・システムは含める）。

        ない・ファイルなら FileNotFoundError、権限がないなら PermissionError、
        ほかの理由なら OSError を投げる。
        """
        ...
