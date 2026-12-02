"""手順の中の呼び出しを、保存の形（呼ぶ手順の id）とツールの形（名前）の間で変える。

保存の中では、呼ぶ手順を id で結ぶので、呼ばれる手順の名前を直しても切れない
（docs/adr/0017-call-storage.md）。I/O はしない。
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, cast

from .model import ARGUMENTS, CALL_PROCEDURE, NAME, OPERATION, Procedure, call_name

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
            stored.append(
                {OPERATION: CALL_PROCEDURE, ARGUMENTS: {PROCEDURE_ID: id_of[callee]}}
            )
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
        shown.append({OPERATION: CALL_PROCEDURE, ARGUMENTS: {NAME: name_of[stored_id]}})
    return tuple(shown)
