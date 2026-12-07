"""機能 write_file。文字列をファイルに書く。

docs/design/write.md。改行は変えず、BOM は頼まれたときだけ付ける。表せない文字は
置き換えずに断る。親のフォルダは作らない。昇格しない。
"""

from __future__ import annotations

import codecs
from typing import Literal

from pydantic import BaseModel, ConfigDict

from ..core.feature import Feature
from ..core.files import (
    MAX_FILE_BYTES,
    FileWritePort,
    require_absolute_path,
    write_bytes,
)
from ..core.problem import FileTooLargeError, TextEncodeFailedError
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
    require_absolute_path(args.path)  # WRITE-SEQ-02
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
    write_bytes(args.path, data, writer)  # WRITE-SEQ-01, 02, 03, 05, 06


FEATURE = Feature(
    name="write_file",
    arguments=WriteFileArguments,
    run=lambda args: write_file(args, WindowsFileWriter()),
)
