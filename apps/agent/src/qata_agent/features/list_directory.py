"""機能 list_directory。フォルダの直下を、名前の順に一覧する。

docs/design/directory.md。リンクはたどらず、下のフォルダには降りない。
"""

from __future__ import annotations

from pathlib import PureWindowsPath
from typing import Any

from pydantic import BaseModel, ConfigDict

from ..core.feature import Feature
from ..core.files import MAX_ENTRIES, DirectoryPort, DirEntry
from ..core.filetime import format_filetime
from ..core.problem import (
    FileAccessDeniedError,
    FileReadFailedError,
    InvalidPathError,
    NoSuchDirectoryError,
)
from ..windows.directory import WindowsDirectory


class ListDirectoryArguments(BaseModel):
    """path は文字列。ほかの欄・名前は invalid_arguments。"""

    model_config = ConfigDict(extra="forbid", strict=True)

    path: str


def _utf16(text: str) -> bytes:
    return text.encode("utf-16-be", "surrogatepass")


def _order(entry: DirEntry) -> tuple[bytes, bytes]:
    """大文字と小文字を区別しない序数の比較（UTF-16 の符号単位の順）の鍵。

    同じになる名前（大文字と小文字だけが違う）は、名前そのものの順で決める。
    """
    folded = "".join(c.upper() if len(c.upper()) == 1 else c for c in entry.name)
    return _utf16(folded), _utf16(entry.name)


def list_directory(
    args: ListDirectoryArguments, folders: DirectoryPort
) -> dict[str, Any]:
    if "\0" in args.path:  # LIST-SEQ-02。NUL で切れて別のフォルダを開かないため
        raise InvalidPathError("path に NUL は使えない")
    if not PureWindowsPath(args.path).is_absolute():  # LIST-SEQ-02
        raise InvalidPathError("path は絶対パスだけを受け付ける")
    try:
        found = folders.scan(args.path)
    except FileNotFoundError as e:  # LIST-SEQ-03
        raise NoSuchDirectoryError("フォルダがない（ファイルを含む）") from e
    except PermissionError as e:  # LIST-SEQ-04
        raise FileAccessDeniedError("権限がない") from e
    except OSError as e:  # LIST-SEQ-05
        raise FileReadFailedError(f"読めなかった（{type(e).__name__}）") from e
    ordered = sorted(found, key=_order)  # LIST-ORD-01
    return {  # LIST-SEQ-01、LIST-LIM-01、LIST-LIM-02
        "entries": [
            {
                "name": e.name,
                "type": e.type,
                "size": e.size,
                "modified": format_filetime(e.modified),
            }
            for e in ordered[:MAX_ENTRIES]
        ],
        "truncated": len(ordered) > MAX_ENTRIES,
    }


FEATURE = Feature(
    name="list_directory",
    arguments=ListDirectoryArguments,
    run=lambda args: list_directory(args, WindowsDirectory()),
)
