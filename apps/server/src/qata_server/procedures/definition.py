"""保存する手順を、create・update の引数から作る。I/O はしない。

図や表は docs/design/procedures.md の PROC-ARGS-01〜15、
docs/design/procedure-call.md の CALL-ARGS（call_procedure）、
docs/design/procedure-values.md の VAL-DEF・VAL-REF・VAL-ARGS。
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
    PARAMETERS,
    PROCEDURE_OPERATION_NAMES,
    Call,
    Procedure,
    invalid,
    parse_name,
)
from .parameters import parse_parameters, types_of
from .references import VALUES, literal_arguments
from .values import parse_values


def parse_procedure(
    tool: str, arguments: Mapping[str, Any] | None, key_names: Collection[str]
) -> Procedure:
    """create・update の引数から、手順を取り出す。誤っていれば invalid_arguments。

    上の行から順に見る（PROC-ARGS-01〜15）。渡した値は、説明に載せない。
    """
    args = arguments or {}
    known = (NAME, DESCRIPTION, PARAMETERS, OPERATIONS)
    others = sorted(key for key in args if key not in known)
    if others:
        raise invalid(f"{tool} が取らない引数：{names_text(others)}")
    missing = [key for key in (NAME, OPERATIONS) if key not in args]
    if missing:
        raise invalid(f"{tool} には引数 {', '.join(missing)} が要る")
    name = parse_name(args[NAME])
    description = _parse_description(args.get(DESCRIPTION), given=DESCRIPTION in args)
    parameters = parse_parameters(args[PARAMETERS]) if PARAMETERS in args else ()
    operations = _parse_operations(args[OPERATIONS], key_names, types_of(parameters))
    return Procedure(name, description, operations, parameters)


def _parse_description(value: object, *, given: bool) -> str | None:
    if not given:
        return None
    if not isinstance(value, str):
        raise invalid(f"{DESCRIPTION} は、文字で渡す")
    if len(value) > MAX_DESCRIPTION_CHARS:
        raise invalid(f"{DESCRIPTION} は、{MAX_DESCRIPTION_CHARS} 文字までにする")
    return value


def _parse_operations(
    value: object, key_names: Collection[str], parameters: Mapping[str, str]
) -> tuple[dict[str, Any], ...]:
    if not isinstance(value, list):
        raise invalid(f"{OPERATIONS} は、操作の並びで渡す")
    items = cast("list[object]", value)
    if not 1 <= len(items) <= MAX_OPERATIONS:
        raise invalid(f"{OPERATIONS} は、1〜{MAX_OPERATIONS} 個にする")
    checked: list[dict[str, Any]] = []
    for number, item in enumerate(items, start=1):
        try:
            checked.append(check_operation(item, key_names, parameters)[1])
        except QataError as exc:
            raise invalid(
                f"{OPERATIONS} の {number} 番目の操作：{exc.message}"
            ) from exc
    return tuple(checked)


def check_operation(
    item: object, key_names: Collection[str], parameters: Mapping[str, str]
) -> tuple[Step | Call, dict[str, Any]]:
    """手順の中の操作を一つ確かめる（PROC-ARGS-09〜14、CALL-ARGS、VAL-REF）。

    parameters は、参照できるパラメータの名前と種類（この操作を書いた手順のもの）。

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
    literal = literal_arguments(name, args, parameters, key_names)
    if name == CALL_PROCEDURE:
        call = parse_call_arguments(args, parameters)
        return call, {OPERATION: name, ARGUMENTS: args}
    step = prepare(name, literal, key_names)
    return step, {OPERATION: name, ARGUMENTS: args}


def parse_call_arguments(
    arguments: Mapping[str, Any], parameters: Mapping[str, str]
) -> Call:
    """call_procedure の引数から、呼ぶ手順の名前と渡す値を取り出す（CALL-ARGS）。

    上の行から順に見る。誤っていれば invalid_arguments。渡した値は、説明に載せない。
    """
    others = sorted(key for key in arguments if key not in (NAME, VALUES))
    if others:
        raise invalid(f"{CALL_PROCEDURE} が取らない引数：{names_text(others)}")
    if NAME not in arguments:
        raise invalid(f"{CALL_PROCEDURE} には引数 {NAME} が要る")
    name = parse_name(arguments[NAME])
    values = parse_values(arguments.get(VALUES, {}), parameters)
    return Call(name, values)
