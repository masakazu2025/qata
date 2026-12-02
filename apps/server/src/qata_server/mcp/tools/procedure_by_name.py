"""名前で指した手順を扱うツール get_procedure・rename_procedure・delete_procedure。

図や表は docs/design/procedures.md。引数を確かめてから、中身（ProcedureService）を呼ぶ。
"""

from __future__ import annotations

from typing import Any

from mcp.types import CallToolResult, Tool

from ...procedures.lookup import parse_name_argument, parse_rename_arguments
from ...procedures.schema import NAME_ONLY_SCHEMA, RENAME_SCHEMA
from . import register
from .procedures import (
    FAILED,
    ProcedureBackend,
    json_text,
    text_result,
)

GET_PROCEDURE = "get_procedure"
RENAME_PROCEDURE = "rename_procedure"
DELETE_PROCEDURE = "delete_procedure"

GET_TOOL = Tool(
    name=GET_PROCEDURE,
    description=(
        "名前で指した手順の中身を返す。保存したときの name・description・operations を"
        "JSON の文字で返す（説明を省いて保存したものは description を出さない）。"
        "call_procedure の name は、呼ばれる手順の今の名前で返る。"
        "parameters と参照は、保存したとおりに返る"
        "（parameters を省いたものは出さない）。"
        "ない名前は procedure_not_found になる。"
    ),
    input_schema=NAME_ONLY_SCHEMA,
)


@register(GET_PROCEDURE, lambda: GET_TOOL)
async def get_procedure(
    backend: ProcedureBackend, arguments: dict[str, Any] | None
) -> CallToolResult:
    name = parse_name_argument(GET_PROCEDURE, arguments)
    procedure = await backend.procedures.get(name)
    body: dict[str, Any] = {"name": procedure.name}
    if procedure.description is not None:
        body["description"] = procedure.description
    if procedure.parameters:
        body["parameters"] = [one.as_dict() for one in procedure.parameters]
    body["operations"] = list(procedure.operations)
    return text_result(json_text(body))


RENAME_TOOL = Tool(
    name=RENAME_PROCEDURE,
    description=(
        "名前で指した手順の名前を直す。中身は変えない。"
        "new_name が name と同じときは、何も変えずに同じ文字を返す。"
        "ない名前は procedure_not_found、new_name の手順がもうあるときは "
        "procedure_already_exists になる（どちらの手順も変えない）。"
        f"{FAILED}"
    ),
    input_schema=RENAME_SCHEMA,
)


@register(RENAME_PROCEDURE, lambda: RENAME_TOOL)
async def rename_procedure(
    backend: ProcedureBackend, arguments: dict[str, Any] | None
) -> CallToolResult:
    name, new_name = parse_rename_arguments(RENAME_PROCEDURE, arguments)
    await backend.procedures.rename(name, new_name)
    return text_result(f"手順 {name} の名前を {new_name} に直した")


DELETE_TOOL = Tool(
    name=DELETE_PROCEDURE,
    description=(
        "名前で指した手順を消す。ない名前は procedure_not_found になる。"
        "ほかの手順から call_procedure で呼ばれている手順は、消さずに "
        f"procedure_in_use になる（再生中かどうかと関係なく）。{FAILED}"
    ),
    input_schema=NAME_ONLY_SCHEMA,
)


@register(DELETE_PROCEDURE, lambda: DELETE_TOOL)
async def delete_procedure(
    backend: ProcedureBackend, arguments: dict[str, Any] | None
) -> CallToolResult:
    name = parse_name_argument(DELETE_PROCEDURE, arguments)
    await backend.procedures.delete(name)
    return text_result(f"手順 {name} を消した")
