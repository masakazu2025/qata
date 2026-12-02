"""名前で手順を指すツールの引数と、REST の本文の確かめ。I/O はしない。

図や表は docs/design/procedures.md の PROC-ARGS-16〜24、
docs/design/procedure-values.md の VAL-ARGS、rest-write.md の REST-JSON。
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from typing import Any, cast

from ..operations.model import names_text
from .definition import parse_procedure
from .model import NAME, Procedure, invalid, parse_name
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
    fields = _object(body)
    if any(key != VALUES for key in fields):
        raise invalid(f"本文の欄は、{VALUES} だけにする")
    return parse_values(fields.get(VALUES, {}))


def parse_procedure_body(
    tool: str,
    body: object,
    key_names: Collection[str],
    path_name: str | None = None,
) -> Procedure:
    """REST の作る・直すの本文から、手順を取り出す（REST-JSON-03・04）。

    確かめと説明は、同じ中身のツール tool と同じ。
    path_name は直すときのパスの名前で、本文の name が違えば断る（REST-PUT-03）。
    """
    procedure = parse_procedure(tool, _object(body), key_names)
    if path_name is not None and procedure.name != path_name:
        raise invalid("本文の name は、パスの名前と同じにする（名前は PATCH で直す）")
    return procedure


def parse_rename_body(body: object) -> str:
    """REST の名前を直す本文から、新しい名前を取り出す（REST-JSON-05〜07）。"""
    fields = _object(body)
    if any(key != NAME for key in fields):
        raise invalid(f"本文の欄は、{NAME} だけにする")
    if NAME not in fields:
        raise invalid(f"本文には欄 {NAME} が要る")
    return parse_name(fields[NAME])


def _object(body: object) -> dict[str, Any]:
    if not isinstance(body, dict):
        raise invalid("本文は、JSON のオブジェクトにする")
    return cast("dict[str, Any]", body)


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
