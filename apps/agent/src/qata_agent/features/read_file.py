"""機能 read_file。ファイルを読み、文字列で返す。

docs/design/file.md。読むだけで開き、改行は変えない。昇格しない。
"""

from __future__ import annotations

import codecs
from pathlib import PureWindowsPath
from typing import Literal

from pydantic import BaseModel, ConfigDict

from ..core.feature import Feature
from ..core.files import MAX_FILE_BYTES, FilePort
from ..core.problem import (
    FileAccessDeniedError,
    FileReadFailedError,
    FileTooLargeError,
    InvalidPathError,
    NoSuchFileError,
    TextDecodeFailedError,
)
from ..windows.files import WindowsFiles

# 契約の文字コードの名前 → 読み方。BOM は外す（utf-16 は BOM でバイト順を決める）
_CODECS = {"utf-8": "utf-8-sig", "utf-16": "utf-16", "cp932": "cp932"}


class ReadFileArguments(BaseModel):
    """path は文字列、encoding は決めた三つ。ほかの欄・名前は invalid_arguments。"""

    model_config = ConfigDict(extra="forbid", strict=True)

    path: str
    encoding: Literal["utf-8", "utf-16", "cp932"] = "utf-8"


def read_file(args: ReadFileArguments, files: FilePort) -> str:
    if "\0" in args.path:  # FILE-SEQ-02。NUL で切れて別のファイルを開かないため
        raise InvalidPathError("path に NUL は使えない")
    if not PureWindowsPath(args.path).is_absolute():  # FILE-SEQ-02
        raise InvalidPathError("path は絶対パスだけを受け付ける")
    try:
        data = files.read_head(args.path, MAX_FILE_BYTES + 1)
    except FileNotFoundError as e:  # FILE-SEQ-03
        raise NoSuchFileError("ファイルがない（フォルダを含む）") from e
    except PermissionError as e:  # FILE-SEQ-04
        raise FileAccessDeniedError(
            "権限がない、またはほかのプロセスが排他で開いている"
        ) from e
    except OSError as e:  # FILE-SEQ-07
        raise FileReadFailedError(f"読めなかった（{type(e).__name__}）") from e
    if len(data) > MAX_FILE_BYTES:  # FILE-SEQ-05
        raise FileTooLargeError(f"ファイルが上限（{MAX_FILE_BYTES} バイト）を超える")
    try:
        return data.decode(_CODECS[args.encoding])  # FILE-SEQ-01
    except UnicodeDecodeError as e:  # FILE-SEQ-06
        bom = len(codecs.BOM_UTF8) if data.startswith(codecs.BOM_UTF8) else 0
        position = e.start + (bom if args.encoding == "utf-8" else 0)
        raise TextDecodeFailedError(
            f"{args.encoding} で読めない（{position} バイト目）"
        ) from None


FEATURE = Feature(
    name="read_file",
    arguments=ReadFileArguments,
    run=lambda args: read_file(args, WindowsFiles()),
)
