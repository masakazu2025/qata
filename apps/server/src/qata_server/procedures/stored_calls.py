"""手順の中の呼び出しを、保存の形（呼ぶ手順の id）とツールの形（名前）の間で変える。

保存の中では、呼ぶ手順を id で結ぶので、呼ばれる手順の名前を直しても切れない
（docs/adr/0017-call-storage.md）。I/O はしない。
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, cast

from ..errors import QataError
from .model import ARGUMENTS, CALL_PROCEDURE, NAME, OPERATION, Procedure, call_name
from .parameters import Parameter, parse_parameters
from .references import VALUES

PROCEDURE_ID = "procedure_id"


@dataclass(frozen=True)
class Snapshot:
    """保存先から一度に読んだ手順の全体。

    読めない手順（保存先が手で直されたなど）は、名前だけを unreadable に持つ。
    読めない手順が一つあっても、関係のない手順の保存・再生は止めない（CALL-CAUSE-08）。
    """

    procedures: dict[str, Procedure]
    unreadable: frozenset[str] = frozenset()

    def has(self, name: str) -> bool:
        return name in self.procedures or name in self.unreadable


def to_stored(
    operations: Sequence[dict[str, Any]], id_of: Mapping[str, str]
) -> list[dict[str, Any]]:
    """呼ぶ手順の名前を id にする。名前の手順が保存先になければ ValueError。"""
    stored: list[dict[str, Any]] = []
    for operation in operations:
        callee = call_name(operation)
        if callee is None:
            stored.append(operation)
        elif callee in id_of:
            arguments = {PROCEDURE_ID: id_of[callee]}
            stored.append(_call(arguments, operation[ARGUMENTS]))
        else:
            raise ValueError("呼ぶ手順が保存先にない")
    return stored


def from_stored(
    operations: Sequence[dict[str, Any]], name_of: Mapping[str, str]
) -> tuple[dict[str, Any], ...]:
    """呼ぶ手順の id を、今の名前にする。id の手順がなければ ValueError。"""
    shown: list[dict[str, Any]] = []
    for operation in operations:
        arguments = operation.get(ARGUMENTS)
        if operation.get(OPERATION) != CALL_PROCEDURE or not isinstance(
            arguments, dict
        ):
            shown.append(operation)
            continue
        stored_id = cast("dict[str, Any]", arguments).get(PROCEDURE_ID)
        if not isinstance(stored_id, str) or stored_id not in name_of:
            raise ValueError("保存した呼び出しの先が読めない")
        named = {NAME: name_of[stored_id]}
        shown.append(_call(named, cast("dict[str, Any]", arguments)))
    return tuple(shown)


def _call(target: dict[str, Any], source: Mapping[str, Any]) -> dict[str, Any]:
    """呼び出しの操作。渡す値（values）は、書いてあるときだけ、そのまま移す。"""
    if VALUES in source:
        target[VALUES] = source[VALUES]
    return {OPERATION: CALL_PROCEDURE, ARGUMENTS: target}


def build_procedure(
    name: str,
    description: str | None,
    operations: object,
    parameters: object,
    name_of: Mapping[str, str],
) -> Procedure:
    """保存先から読んだ中身を手順にする。形が違えば ValueError（PROC-CAUSE-05）。"""
    if not isinstance(operations, list):
        raise ValueError("保存した操作の並びの形が違う")
    items = cast("list[object]", operations)
    if not all(isinstance(item, dict) for item in items):
        raise ValueError("保存した操作の並びの形が違う")
    shown = from_stored(cast("list[dict[str, Any]]", items), name_of)
    return Procedure(name, description, shown, _parameters(parameters))


def _parameters(stored: object) -> tuple[Parameter, ...]:
    if stored is None:
        return ()
    try:
        return parse_parameters(stored)
    except QataError as exc:
        raise ValueError("保存した parameters の形が違う") from exc
