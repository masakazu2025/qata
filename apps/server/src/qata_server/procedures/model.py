"""手順の値と、引数を確かめる規則。I/O はしない。

図や表は docs/design/procedures.md の PROC-RANGE と PROC-ARGS。
形の正は contracts/schemas/procedure.schema.json。
"""

from __future__ import annotations

import re
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from typing import Any

from ..errors import Code, QataError
from ..operations.execute import OPERATION_NAMES, Step, prepare
from ..operations.model import names_text

NAME = "name"
DESCRIPTION = "description"
OPERATIONS = "operations"
OPERATION = "operation"
ARGUMENTS = "arguments"

MAX_NAME_CHARS = 64
MAX_DESCRIPTION_CHARS = 500
MAX_OPERATIONS = 100

# JSON Schema（ECMAScript）の \s と同じ空白。Python の \s とは、U+FEFF と U+0085 が違う
_SPACE_CODES = [
    *(0x09, 0x0A, 0x0B, 0x0C, 0x0D, 0x20, 0xA0, 0x1680),
    *range(0x2000, 0x200B),
    *(0x2028, 0x2029, 0x202F, 0x205F, 0x3000, 0xFEFF),
]
_SPACE = re.escape("".join(chr(code) for code in _SPACE_CODES))
_NAME = re.compile(
    rf"[^\u0000-\u001f\u007f/{_SPACE}]"
    rf"([^\u0000-\u001f\u007f/]*[^\u0000-\u001f\u007f/{_SPACE}])?"
)


@dataclass(frozen=True)
class Procedure:
    """手順。operations は、確かめ済みの {"operation", "arguments"} の並び。"""

    name: str
    description: str | None
    operations: tuple[dict[str, Any], ...]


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


def is_valid_name(name: str) -> bool:
    return 1 <= len(name) <= MAX_NAME_CHARS and _NAME.fullmatch(name) is not None


def _invalid(message: str) -> QataError:
    return QataError(Code.INVALID_ARGUMENTS, message)


def parse_name_argument(tool: str, arguments: Mapping[str, Any] | None) -> str:
    """get・delete・run の引数から、手順の名前を取り出す（PROC-ARGS-16〜19）。"""
    args = arguments or {}
    others = sorted(key for key in args if key != NAME)
    if others:
        raise _invalid(f"{tool} が取らない引数：{names_text(others)}")
    if NAME not in args:
        raise _invalid(f"{tool} には引数 {NAME} が要る")
    name = args[NAME]
    if not isinstance(name, str):
        raise _invalid(f"{NAME} は、文字で渡す")
    return name


def parse_no_arguments(tool: str, arguments: Mapping[str, Any] | None) -> None:
    """list_procedures は引数を取らない（PROC-ARGS-20）。"""
    if arguments:
        raise _invalid(f"{tool} は引数を取らない：{names_text(sorted(arguments))}")


def parse_procedure(
    tool: str, arguments: Mapping[str, Any] | None, key_names: Collection[str]
) -> Procedure:
    """create・update の引数から、手順を取り出す。誤っていれば invalid_arguments。

    上の行から順に見る（PROC-ARGS-01〜15）。渡した値は、説明に載せない。
    """
    args = arguments or {}
    others = sorted(key for key in args if key not in (NAME, DESCRIPTION, OPERATIONS))
    if others:
        raise _invalid(f"{tool} が取らない引数：{names_text(others)}")
    missing = [key for key in (NAME, OPERATIONS) if key not in args]
    if missing:
        raise _invalid(f"{tool} には引数 {', '.join(missing)} が要る")
    name = _parse_name(args[NAME])
    description = _parse_description(args.get(DESCRIPTION), given=DESCRIPTION in args)
    operations = _parse_operations(args[OPERATIONS], key_names)
    return Procedure(name, description, operations)


def _parse_name(value: object) -> str:
    if not isinstance(value, str):
        raise _invalid(f"{NAME} は、文字で渡す")
    if not is_valid_name(value):
        raise _invalid(
            f"{NAME} は、1〜{MAX_NAME_CHARS} 文字で、"
            "前後に空白を置かず、制御文字と / を入れない"
        )
    return value


def _parse_description(value: object, *, given: bool) -> str | None:
    if not given:
        return None
    if not isinstance(value, str):
        raise _invalid(f"{DESCRIPTION} は、文字で渡す")
    if len(value) > MAX_DESCRIPTION_CHARS:
        raise _invalid(f"{DESCRIPTION} は、{MAX_DESCRIPTION_CHARS} 文字までにする")
    return value


def _parse_operations(
    value: object, key_names: Collection[str]
) -> tuple[dict[str, Any], ...]:
    if not isinstance(value, list):
        raise _invalid(f"{OPERATIONS} は、操作の並びで渡す")
    items: list[object] = list(value)  # pyright: ignore[reportUnknownArgumentType]
    if not 1 <= len(items) <= MAX_OPERATIONS:
        raise _invalid(f"{OPERATIONS} は、1〜{MAX_OPERATIONS} 個にする")
    checked: list[dict[str, Any]] = []
    for number, item in enumerate(items, start=1):
        try:
            checked.append(check_operation(item, key_names)[1])
        except QataError as exc:
            raise _invalid(
                f"{OPERATIONS} の {number} 番目の操作：{exc.message}"
            ) from exc
    return tuple(checked)


def check_operation(
    item: object, key_names: Collection[str]
) -> tuple[Step, dict[str, Any]]:
    """手順の中の操作を一つ確かめる（PROC-ARGS-09〜14）。

    確かめ済みの操作と、保存する形（operation・arguments の順）を返す。
    誤っていれば、番号を付けない説明の invalid_arguments。
    """
    if not isinstance(item, dict):
        raise _invalid(f"{OPERATION} と {ARGUMENTS} を持つオブジェクトで渡す")
    fields: dict[str, Any] = dict(item)  # pyright: ignore[reportUnknownArgumentType]
    others = sorted(str(key) for key in fields if key not in (OPERATION, ARGUMENTS))
    if others:
        raise _invalid(f"取らない欄：{names_text(others)}")
    missing = [key for key in (OPERATION, ARGUMENTS) if key not in fields]
    if missing:
        raise _invalid(f"欄 {', '.join(missing)} が要る")
    name = fields[OPERATION]
    if not isinstance(name, str) or name not in OPERATION_NAMES:
        raise _invalid(f"{OPERATION} は、{'・'.join(OPERATION_NAMES)} のどれかにする")
    arguments = fields[ARGUMENTS]
    if not isinstance(arguments, dict):
        raise _invalid(f"{ARGUMENTS} は、オブジェクトで渡す")
    args: dict[str, Any] = dict(arguments)  # pyright: ignore[reportUnknownArgumentType]
    step = prepare(name, args, key_names)
    return step, {OPERATION: name, ARGUMENTS: args}
