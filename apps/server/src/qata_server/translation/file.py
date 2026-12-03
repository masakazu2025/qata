"""位置の表のファイルを読む。

図や表は docs/design/position-tables.md の PTBL-FILE・PTBL-CAUSE-02〜07。
失敗の説明は理由だけにし、場所と OS の文（場所が入る）は載せない。
"""

from __future__ import annotations

import stat
from pathlib import Path

from ..errors import Code, QataError
from .model import MAX_FILE_BYTES


def read_table_file(path: str) -> str:
    """ファイルの中身を、先頭の BOM を除いた文字にする。読めなければ投げる。"""
    data = _read_bytes(Path(path))
    if len(data) > MAX_FILE_BYTES:
        raise _unreadable("ファイルが 10 MiB を超える")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise _unreadable("ファイルを UTF-8 として読めない") from None


def _read_bytes(path: Path) -> bytes:
    """上限より 1 バイト多くまで読む（読んでいる間に大きくなっても、読みすぎない）。"""
    try:
        # デバイス（NUL・CON など）は開くと待つことがあるので、開く前に見る
        if not stat.S_ISREG(path.stat().st_mode):
            raise _unreadable("フォルダか、通常のファイルでない")
        with path.open("rb") as file:
            return file.read(MAX_FILE_BYTES + 1)
    except (FileNotFoundError, NotADirectoryError):
        raise _unreadable("ファイルがない") from None
    except PermissionError:
        raise _unreadable("ファイルを読む権限がない") from None
    except (OSError, ValueError):  # ValueError は、OS に渡せない文字を含む場所
        raise _unreadable("ファイルを読めない") from None


def _unreadable(reason: str) -> QataError:
    return QataError(Code.POSITION_TABLE_FILE_UNREADABLE, reason)
