"""手順の値と、引数を確かめる規則。I/O はしない。

図や表は docs/design/procedures.md の PROC-RANGE と PROC-ARGS、
docs/design/procedure-call.md の CALL-ARGS（call_procedure）。
形の正は contracts/schemas/procedure.schema.json。
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass
from typing import Any, Literal, cast

from ..errors import Code, QataError
from ..operations.execute import OPERATION_NAMES, Step, prepare
from ..operations.model import names_text
from .names import MAX_NAME_CHARS, is_valid_name

NAME = "name"
DESCRIPTION = "description"
OPERATIONS = "operations"
OPERATION = "operation"
ARGUMENTS = "arguments"
# 手順の中だけの操作。同じ名前のツールがなく、ほかの保存した手順を名前で呼ぶ
CALL_PROCEDURE = "call_procedure"
# 手順に書ける操作の名前。実行する操作（OPERATION_NAMES）と、手順を呼ぶ操作
PROCEDURE_OPERATION_NAMES = (*OPERATION_NAMES, CALL_PROCEDURE)

MAX_DESCRIPTION_CHARS = 500
MAX_OPERATIONS = 100

# 名前を直した結果（store.py が返し、service.py が code にする）
RenameResult = Literal["renamed", "missing", "exists"]


@dataclass(frozen=True)
class Procedure:
    """手順。operations は、確かめ済みの {"operation", "arguments"} の並び。"""

    name: str
    description: str | None
    operations: tuple[dict[str, Any], ...]


@dataclass(frozen=True)
class Call:
    """確かめ終えた call_procedure。name は、呼ぶ手順の名前。"""

    name: str


@dataclass(frozen=True)
class Summary:
    """list_procedures の一件。"""

    name: str
    description: str
    operation_count: int


@dataclass(frozen=True)
class RunResult:
    """最後まで実行できた再生。images は、撮った PNG の並び（撮った順）。"""

    name: str
    operation_count: int
    images: tuple[bytes, ...]


def call_name(operation: object) -> str | None:
    """保存した操作が call_procedure なら、呼ぶ手順の名前。そうでなければ None。

    保存先の中身が決まりから外れていても落ちない（確かめ直しで断る）。
    """
    if not isinstance(operation, dict):
        return None
    fields = cast("dict[str, Any]", operation)
    arguments = fields.get(ARGUMENTS)
    if fields.get(OPERATION) != CALL_PROCEDURE or not isinstance(arguments, dict):
        return None
    name = cast("dict[str, Any]", arguments).get(NAME)
    return name if isinstance(name, str) else None


def invalid(message: str) -> QataError:
    return QataError(Code.INVALID_ARGUMENTS, message)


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


def parse_name(value: object, field: str = NAME) -> str:
    if not isinstance(value, str):
        raise invalid(f"{field} は、文字で渡す")
    if not is_valid_name(value):
        raise invalid(
            f"{field} は、1〜{MAX_NAME_CHARS} 文字で、"
            "前後に空白を置かず、制御文字と / を入れない"
        )
    return value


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
