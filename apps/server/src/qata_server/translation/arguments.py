"""位置の表のツールの引数の確かめ。I/O はしない。

図や表は docs/design/position-tables.md の PTBL-ARGS。
誤りは invalid_arguments。渡した値（場所・名前）は、説明に載せない。
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from ..errors import Code, QataError
from ..operations.model import as_integer, names_text
from .check import NAME_RULE, is_name
from .model import CONFIGURATION, ELEMENT, SCREEN_STATE, VERSION, Query

PATH = "path"

# ドライブ文字と :\ か :/ で始まる場所だけを、絶対の場所とする（PTBL-ARGS-04・05）
_DRIVE_ABSOLUTE = re.compile(r"[A-Za-z]:[\\/]")


def parse_import_arguments(tool: str, arguments: Mapping[str, Any] | None) -> str:
    """読み込むファイルの場所を取り出す（PTBL-ARGS-01〜05）。"""
    args = arguments or {}
    _refuse_others(tool, args, (PATH,))
    _require(tool, args, (PATH,))
    path = args[PATH]
    if not isinstance(path, str) or not path:
        raise _invalid(f"{PATH} は、空でない文字で渡す")
    if not _DRIVE_ABSOLUTE.match(path):
        raise _invalid(f"{PATH} は、ドライブ文字と :\\ か :/ で始まる絶対の場所で渡す")
    return path


def parse_look_up_arguments(tool: str, arguments: Mapping[str, Any] | None) -> Query:
    """引くときに指すものを取り出す（PTBL-ARGS-07〜12）。"""
    args = arguments or {}
    names = (CONFIGURATION, SCREEN_STATE, ELEMENT)
    _refuse_others(tool, args, (*names, VERSION))
    _require(tool, args, names)
    for key in names:
        if not is_name(args[key]):
            raise _invalid(f"{key} は、{NAME_RULE}")
    version = None
    if VERSION in args:
        version = as_integer(args[VERSION])
        if version is None or version < 1:
            raise _invalid(f"{VERSION} は、1 以上の整数で渡す")
    return Query(args[CONFIGURATION], args[SCREEN_STATE], args[ELEMENT], version)


def _refuse_others(tool: str, args: Mapping[str, Any], known: tuple[str, ...]) -> None:
    others = sorted(key for key in args if key not in known)
    if others:
        raise _invalid(f"{tool} が取らない引数：{names_text(others)}")


def _require(tool: str, args: Mapping[str, Any], needed: tuple[str, ...]) -> None:
    missing = [key for key in needed if key not in args]
    if missing:
        raise _invalid(f"{tool} には引数 {', '.join(missing)} が要る")


def _invalid(message: str) -> QataError:
    return QataError(Code.INVALID_ARGUMENTS, message)
