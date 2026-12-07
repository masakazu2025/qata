"""機能 write_file。文字列をファイルに書く。

docs/design/write.md。改行は変えず、BOM は頼まれたときだけ付ける。表せない文字は
置き換えずに断る。親のフォルダは作らない。昇格しない。
"""

from __future__ import annotations

import codecs
from pathlib import PureWindowsPath
from typing import Literal

from pydantic import BaseModel, ConfigDict

from ..core.feature import Feature
from ..core.files import MAX_FILE_BYTES, FileWritePort
from ..core.problem import (
    FileAccessDeniedError,
    FileTooLargeError,
    FileWriteFailedError,
    InvalidPathError,
    NoSuchDirectoryError,
    PathIsDirectoryError,
    TextEncodeFailedError,
)
from ..windows.file_write import WindowsFileWriter

# 契約の文字コードの名前 → （書き方, BOM）。utf-16 はリトルエンディアン
_CODECS = {
    "utf-8": ("utf-8", codecs.BOM_UTF8),
    "utf-16": ("utf-16-le", codecs.BOM_UTF16_LE),
    "cp932": ("cp932", b""),
}


class WriteFileArguments(BaseModel):
    """path・content は文字列、encoding は決めた三つ、bom は真偽値。ほかは断る。"""

    model_config = ConfigDict(extra="forbid", strict=True)

    path: str
    content: str
    encoding: Literal["utf-8", "utf-16", "cp932"] = "utf-8"
    bom: bool = False


def write_file(args: WriteFileArguments, writer: FileWritePort) -> None:
    if "\0" in args.path:  # WRITE-SEQ-02。NUL で切れて別のファイルに書かないため
        raise InvalidPathError("path に NUL は使えない")
    if not PureWindowsPath(args.path).is_absolute():  # WRITE-SEQ-02
        raise InvalidPathError("path は絶対パスだけを受け付ける")
    codec, bom = _CODECS[args.encoding]
    try:
        body = args.content.encode(codec)  # 置き換えない
    except UnicodeEncodeError as e:  # WRITE-ENC-02
        raise TextEncodeFailedError(
            f"{args.encoding} で表せない文字がある（{e.start} 文字目）"
        ) from e
    data = bom + body if args.bom else body  # WRITE-ENC-01、WRITE-ENC-03
    if len(data) > MAX_FILE_BYTES:  # WRITE-SEQ-07。書かない
        raise FileTooLargeError(f"書くバイト数が上限（{MAX_FILE_BYTES}）を超える")
    try:
        writer.write(args.path, data)  # WRITE-SEQ-01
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


FEATURE = Feature(
    name="write_file",
    arguments=WriteFileArguments,
    run=lambda args: write_file(args, WindowsFileWriter()),
)
