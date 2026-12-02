"""保存する手順を、create・update の引数から作る。I/O はしない。

図や表は docs/design/procedures.md の PROC-ARGS-01〜15、
docs/design/procedure-call.md の CALL-ARGS（call_procedure）。
形の正は contracts/schemas/procedure.schema.json。
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from typing import Any, cast

from ..errors import QataError
from ..operations.execute import Step, prepare
from ..operations.model import names_text
from .model import (
    ARGUMENTS,
    CALL_PROCEDURE,
    DESCRIPTION,
    MAX_DESCRIPTION_CHARS,
    MAX_OPERATIONS,
    NAME,
    OPERATION,
    OPERATIONS,
    PROCEDURE_OPERATION_NAMES,
    Call,
    Procedure,
    invalid,
    parse_name,
)


def parse_procedure(
    tool: str, arguments: Mapping[str, Any] | None, key_names: Collection[str]
) -> Procedure:
    """create・update の引数から、手順を取り出す。誤っていれば invalid_arguments。

    上の行から順に見る（PROC-ARGS-01〜15）。渡した値は、説明に載せない。
    """
    args = arguments or {}
    others = sorted(key for key in args if key not in (NAME, DESCRIPTION, OPERATIONS))
    if others:
        raise invalid(f"{tool} が取らない引数：{names_text(others)}")
    missing = [key for key in (NAME, OPERATIONS) if key not in args]
    if missing:
        raise invalid(f"{tool} には引数 {', '.join(missing)} が要る")
    name = parse_name(args[NAME])
    description = _parse_description(args.get(DESCRIPTION), given=DESCRIPTION in args)
    operations = _parse_operations(args[OPERATIONS], key_names)
    return Procedure(name, description, operations)


def _parse_description(value: object, *, given: bool) -> str | None:
    if not given:
        return None
    if not isinstance(value, str):
        raise invalid(f"{DESCRIPTION} は、文字で渡す")
    if len(value) > MAX_DESCRIPTION_CHARS:
        raise invalid(f"{DESCRIPTION} は、{MAX_DESCRIPTION_CHARS} 文字までにする")
    return value


def _parse_operations(
    value: object, key_names: Collection[str]
) -> tuple[dict[str, Any], ...]:
    if not isinstance(value, list):
        raise invalid(f"{OPERATIONS} は、操作の並びで渡す")
    items = cast("list[object]", value)
    if not 1 <= len(items) <= MAX_OPERATIONS:
        raise invalid(f"{OPERATIONS} は、1〜{MAX_OPERATIONS} 個にする")
    checked: list[dict[str, Any]] = []
    for number, item in enumerate(items, start=1):
        try:
            checked.append(check_operation(item, key_names)[1])
        except QataError as exc:
            raise invalid(
                f"{OPERATIONS} の {number} 番目の操作：{exc.message}"
            ) from exc
    return tuple(checked)


def check_operation(
    item: object, key_names: Collection[str]
) -> tuple[Step | Call, dict[str, Any]]:
    """手順の中の操作を一つ確かめる（PROC-ARGS-09〜14、CALL-ARGS）。

    確かめ済みの操作（実行する操作は Step、手順を呼ぶ操作は Call）と、
    保存する形（operation・arguments の順）を返す。
    誤っていれば、番号を付けない説明の invalid_arguments。
    """
    if not isinstance(item, dict):
        raise invalid(f"{OPERATION} と {ARGUMENTS} を持つオブジェクトで渡す")
    fields = cast("dict[str, Any]", item)
    others = sorted(str(key) for key in fields if key not in (OPERATION, ARGUMENTS))
    if others:
        raise invalid(f"取らない欄：{names_text(others)}")
    missing = [key for key in (OPERATION, ARGUMENTS) if key not in fields]
    if missing:
        raise invalid(f"欄 {', '.join(missing)} が要る")
    name = fields[OPERATION]
    if not isinstance(name, str) or name not in PROCEDURE_OPERATION_NAMES:
        raise invalid(
            f"{OPERATION} は、{'・'.join(PROCEDURE_OPERATION_NAMES)} のどれかにする"
        )
    arguments = fields[ARGUMENTS]
    if not isinstance(arguments, dict):
        raise invalid(f"{ARGUMENTS} は、オブジェクトで渡す")
    args = cast("dict[str, Any]", arguments)
    if name == CALL_PROCEDURE:
        return Call(parse_call_arguments(args)), {OPERATION: name, ARGUMENTS: args}
    step = prepare(name, args, key_names)
    return step, {OPERATION: name, ARGUMENTS: args}


def parse_call_arguments(arguments: Mapping[str, Any]) -> str:
    """call_procedure の引数から、呼ぶ手順の名前を取り出す（CALL-ARGS-01〜04）。

    上の行から順に見る。誤っていれば invalid_arguments。渡した値は、説明に載せない。
    """
    others = sorted(key for key in arguments if key != NAME)
    if others:
        raise invalid(f"{CALL_PROCEDURE} が取らない引数：{names_text(others)}")
    if NAME not in arguments:
        raise invalid(f"{CALL_PROCEDURE} には引数 {NAME} が要る")
    return parse_name(arguments[NAME])
