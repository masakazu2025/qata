"""名前で手順を指すツールの引数の確かめ。I/O はしない。

図や表は docs/design/procedures.md の PROC-ARGS-16〜24、
docs/design/procedure-values.md の VAL-ARGS。
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

from ..operations.model import names_text
from .model import NAME, invalid, parse_name
from .references import VALUES
from .values import parse_values

NEW_NAME = "new_name"


def parse_name_argument(tool: str, arguments: Mapping[str, Any] | None) -> str:
    """get・delete の引数から、手順の名前を取り出す（PROC-ARGS-16〜19）。"""
    return _name_among(tool, arguments or {}, (NAME,))


def parse_run_arguments(
    tool: str, arguments: Mapping[str, Any] | None
) -> tuple[str, dict[str, Any]]:
    """run の引数から、手順の名前と渡す値を取り出す（PROC-ARGS-16〜19、VAL-ARGS）。"""
    args = arguments or {}
    name = _name_among(tool, args, (NAME, VALUES))
    return name, parse_values(args.get(VALUES, {}))


def parse_run_body(body: object) -> dict[str, Any]:
    """REST の再生の本文から、渡す値を取り出す（docs/design/rest-api.md の REST-BODY）。

    本文の中身は、説明に載せない。
    """
    if not isinstance(body, dict):
        raise invalid("本文は、JSON のオブジェクトにする")
    fields = cast("dict[str, Any]", body)
    if any(key != VALUES for key in fields):
        raise invalid(f"本文の欄は、{VALUES} だけにする")
    return parse_values(fields.get(VALUES, {}))


def _name_among(tool: str, args: Mapping[str, Any], known: tuple[str, ...]) -> str:
    others = sorted(key for key in args if key not in known)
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
