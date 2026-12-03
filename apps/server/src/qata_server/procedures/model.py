"""手順の値と、引数を確かめる規則。I/O はしない。

図や表は docs/design/procedures.md の PROC-RANGE。引数から手順を作るのは definition.py。
形の正は contracts/schemas/procedure.schema.json。
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Literal, cast

from ..errors import Code, QataError
from ..names import MAX_NAME_CHARS, is_valid_name
from ..operations.execute import OPERATION_NAMES
from .parameters import Parameter

NAME = "name"
DESCRIPTION = "description"
PARAMETERS = "parameters"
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
    """手順。operations は、確かめ済みの {"operation", "arguments"} の並び。

    parameters は、呼ばれるときに受け取る値（なければ空）。
    """

    name: str
    description: str | None
    operations: tuple[dict[str, Any], ...]
    parameters: tuple[Parameter, ...] = ()

    def summary(self) -> Summary:
        """一覧の一件。説明がなければ空の文字。"""
        return Summary(self.name, self.description or "", len(self.operations))

    def as_document(self) -> dict[str, Any]:
        """get_procedure と REST が返す形。省いて保存した欄は出さない。"""
        body: dict[str, Any] = {"name": self.name}
        if self.description is not None:
            body["description"] = self.description
        if self.parameters:
            body["parameters"] = [one.as_dict() for one in self.parameters]
        body["operations"] = list(self.operations)
        return body


@dataclass(frozen=True)
class Call:
    """確かめ終えた call_procedure。

    name は呼ぶ手順の名前、values は渡す値（呼ぶ側のパラメータの参照もある）。
    """

    name: str
    values: Mapping[str, Any]


@dataclass(frozen=True)
class Summary:
    """list_procedures の一件。"""

    name: str
    description: str
    operation_count: int

    def as_document(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "operation_count": self.operation_count,
        }


def list_document(found: list[Summary]) -> dict[str, Any]:
    """list_procedures と REST の一覧が返す形。"""
    return {"procedures": [one.as_document() for one in found]}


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


def parse_name(value: object, field: str = NAME) -> str:
    if not isinstance(value, str):
        raise invalid(f"{field} は、文字で渡す")
    if not is_valid_name(value):
        raise invalid(
            f"{field} は、1〜{MAX_NAME_CHARS} 文字で、"
            "前後に空白を置かず、制御文字と / を入れない"
        )
    return value
