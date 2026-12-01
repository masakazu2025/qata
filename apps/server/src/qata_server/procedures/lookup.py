"""名前で手順を指すツールの引数の確かめ。I/O はしない。

図や表は docs/design/procedures.md の PROC-ARGS-16〜24。
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from ..operations.model import names_text
from .model import NAME, invalid, parse_name

NEW_NAME = "new_name"


def parse_name_argument(tool: str, arguments: Mapping[str, Any] | None) -> str:
    """get・delete・run の引数から、手順の名前を取り出す（PROC-ARGS-16〜19）。"""
    args = arguments or {}
    others = sorted(key for key in args if key != NAME)
    if others:
        raise invalid(f"{tool} が取らない引数：{names_text(others)}")
    if NAME not in args:
        raise invalid(f"{tool} には引数 {NAME} が要る")
    name = args[NAME]
    if not isinstance(name, str):
        raise invalid(f"{NAME} は、文字で渡す")
    return name


def parse_rename_arguments(
    tool: str, arguments: Mapping[str, Any] | None
) -> tuple[str, str]:
    """rename の引数から、今の名前と新しい名前を取り出す（PROC-ARGS-21〜24）。"""
    args = arguments or {}
    others = sorted(key for key in args if key not in (NAME, NEW_NAME))
    if others:
        raise invalid(f"{tool} が取らない引数：{names_text(others)}")
    missing = [key for key in (NAME, NEW_NAME) if key not in args]
    if missing:
        raise invalid(f"{tool} には引数 {', '.join(missing)} が要る")
    for key in (NAME, NEW_NAME):
        if not isinstance(args[key], str):
            raise invalid(f"{key} は、文字で渡す")
    parse_name(args[NEW_NAME], NEW_NAME)
    return args[NAME], args[NEW_NAME]


def parse_no_arguments(tool: str, arguments: Mapping[str, Any] | None) -> None:
    """list_procedures は引数を取らない（PROC-ARGS-20）。"""
    if arguments:
        raise invalid(f"{tool} は引数を取らない：{names_text(sorted(arguments))}")
