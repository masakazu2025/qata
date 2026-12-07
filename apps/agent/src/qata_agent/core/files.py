"""ファイルを読む部品の形。Windows の実装は windows/files.py。"""

from __future__ import annotations

from typing import Protocol

MAX_FILE_BYTES = 10 * 1024 * 1024


class FilePort(Protocol):
    """ファイルを読むだけで開く Windows の部品。機能のテストでは差し替える。"""

    def read_head(self, path: str, limit: int) -> bytes:
        """先頭から、最大で limit バイトを読む。

        ない・フォルダなら FileNotFoundError、権限がない・ほかのプロセスが排他で開いて
        いるなら PermissionError、ほかの理由なら OSError を投げる。待たない。
        """
        ...
