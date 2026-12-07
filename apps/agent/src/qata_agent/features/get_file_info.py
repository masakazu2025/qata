"""機能 get_file_info。ファイルの情報（大きさ・時刻・バージョン・ハッシュ）を返す。

docs/design/file.md。読むだけで開く。ない・フォルダはエラーにせず exists: false。
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import PureWindowsPath
from typing import Any

from pydantic import BaseModel, ConfigDict

from ..core.feature import Feature
from ..core.files import FileInfoPort
from ..core.problem import (
    FileAccessDeniedError,
    FileReadFailedError,
    InvalidPathError,
)
from ..windows.file_info import WindowsFileInfo

_FILETIME_EPOCH = datetime(1601, 1, 1, tzinfo=UTC)
_TICKS_PER_SECOND = 10_000_000


class GetFileInfoArguments(BaseModel):
    """path は文字列、hash は真偽値。ほかの欄・名前は invalid_arguments。"""

    model_config = ConfigDict(extra="forbid", strict=True)

    path: str
    hash: bool = False


def format_filetime(ticks: int) -> str:
    """FILETIME を UTC の ISO 8601（末尾 Z、秒の小数は 7 桁）にする。丸めない。"""
    seconds, fraction = divmod(ticks, _TICKS_PER_SECOND)
    moment = _FILETIME_EPOCH + timedelta(seconds=seconds)
    return f"{moment:%Y-%m-%dT%H:%M:%S}.{fraction:07d}Z"


def get_file_info(args: GetFileInfoArguments, files: FileInfoPort) -> dict[str, Any]:
    if "\0" in args.path:  # INFO-SEQ-02。NUL で切れて別のファイルを開かないため
        raise InvalidPathError("path に NUL は使えない")
    if not PureWindowsPath(args.path).is_absolute():  # INFO-SEQ-02
        raise InvalidPathError("path は絶対パスだけを受け付ける")
    try:
        stat = files.stat(args.path, args.hash)
    except FileNotFoundError:  # INFO-SEQ-03。あるかを確かめる機能なのでエラーにしない
        return {
            "exists": False,
            "size": None,
            "created": None,
            "modified": None,
            "version": None,
            "sha256": None,
        }
    except PermissionError as e:  # INFO-SEQ-04
        raise FileAccessDeniedError(
            "権限がない、またはほかのプロセスが排他で開いている"
        ) from e
    except OSError as e:  # INFO-SEQ-05
        raise FileReadFailedError(f"読めなかった（{type(e).__name__}）") from e
    return {  # INFO-SEQ-01
        "exists": True,
        "size": stat.size,
        "created": format_filetime(stat.created),
        "modified": format_filetime(stat.modified),
        "version": stat.version,
        "sha256": stat.sha256,
    }


FEATURE = Feature(
    name="get_file_info",
    arguments=GetFileInfoArguments,
    run=lambda args: get_file_info(args, WindowsFileInfo()),
)
