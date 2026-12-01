"""手順を保存するツール create_procedure・list_procedures・get_procedure・
update_procedure・delete_procedure。

図や表は docs/design/procedures.md。引数を確かめてから、中身（ProcedureService）を呼ぶ。
失敗は QataError を投げ、ツールの結果の形に変えるのは server.py の口が受け持つ。
"""

from __future__ import annotations

import json
from typing import Any, Protocol

from mcp.types import CallToolResult, TextContent, Tool

from ...operations.key_names import key_names
from ...procedures.model import (
    Procedure,
    Summary,
    parse_name_argument,
    parse_no_arguments,
    parse_procedure,
)
from ...procedures.schema import (
    NAME_ONLY_SCHEMA,
    NO_ARGUMENTS_SCHEMA,
    procedure_input_schema,
)
from . import register

CREATE_PROCEDURE = "create_procedure"
LIST_PROCEDURES = "list_procedures"
GET_PROCEDURE = "get_procedure"
UPDATE_PROCEDURE = "update_procedure"
DELETE_PROCEDURE = "delete_procedure"

WRITABLE = (
    "手順に書ける操作は、take_screenshot（引数なし）、"
    "press_key（key：キーの名前）、tap_screen（x・y：画面の位置）で、"
    "操作の名前と引数は同じ名前のツールと同じ。"
)
FAILED = "失敗したときは、一行目にエラーの code、二行目から説明を書いた文字を返す。"


class ProcedureApi(Protocol):
    async def create(self, procedure: Procedure) -> None: ...

    async def list(self) -> list[Summary]: ...

    async def get(self, name: str) -> Procedure: ...

    async def update(self, procedure: Procedure) -> None: ...

    async def delete(self, name: str) -> None: ...


class ProcedureBackend(Protocol):
    @property
    def procedures(self) -> ProcedureApi: ...


def text_result(text: str) -> CallToolResult:
    return CallToolResult(content=[TextContent(type="text", text=text)])


def json_text(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2)


def create_tool() -> Tool:
    return Tool(
        name=CREATE_PROCEDURE,
        description=(
            "名前を付けた操作の並び（手順）を qata-server に保存する。"
            "名前が手順を指す唯一の手がかりで、作ったあとは変えない。"
            f"{WRITABLE}"
            "同じ名前の手順がもうあるときは procedure_already_exists になる。"
            f"{FAILED}"
        ),
        input_schema=procedure_input_schema(key_names()),
    )


@register(CREATE_PROCEDURE, create_tool)
async def create_procedure(
    backend: ProcedureBackend, arguments: dict[str, Any] | None
) -> CallToolResult:
    procedure = parse_procedure(CREATE_PROCEDURE, arguments, key_names())
    await backend.procedures.create(procedure)
    count = len(procedure.operations)
    return text_result(f"手順 {procedure.name} を保存した（操作 {count} 個）")


LIST_TOOL = Tool(
    name=LIST_PROCEDURES,
    description=(
        "保存した手順を一覧する。名前・説明・操作の個数を、名前の順に並べた "
        'JSON（{"procedures": [...]}）の文字で返す。'
    ),
    input_schema=NO_ARGUMENTS_SCHEMA,
)


@register(LIST_PROCEDURES, lambda: LIST_TOOL)
async def list_procedures(
    backend: ProcedureBackend, arguments: dict[str, Any] | None
) -> CallToolResult:
    parse_no_arguments(LIST_PROCEDURES, arguments)
    found = await backend.procedures.list()
    items = [
        {
            "name": one.name,
            "description": one.description,
            "operation_count": one.operation_count,
        }
        for one in found
    ]
    return text_result(json_text({"procedures": items}))


GET_TOOL = Tool(
    name=GET_PROCEDURE,
    description=(
        "名前で指した手順の中身を返す。保存したときの name・description・operations を"
        "JSON の文字で返す（説明を省いて保存したものは description を出さない）。"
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
    body["operations"] = list(procedure.operations)
    return text_result(json_text(body))


def update_tool() -> Tool:
    return Tool(
        name=UPDATE_PROCEDURE,
        description=(
            "名前で指した手順の説明と操作の並びを、渡したもので置き換える。"
            "名前は変えない。description を省くと、説明のない手順になる"
            "（今の説明は残さない）。"
            f"{WRITABLE}ない名前は procedure_not_found になる。{FAILED}"
        ),
        input_schema=procedure_input_schema(key_names()),
    )


@register(UPDATE_PROCEDURE, update_tool)
async def update_procedure(
    backend: ProcedureBackend, arguments: dict[str, Any] | None
) -> CallToolResult:
    procedure = parse_procedure(UPDATE_PROCEDURE, arguments, key_names())
    await backend.procedures.update(procedure)
    count = len(procedure.operations)
    return text_result(f"手順 {procedure.name} を直した（操作 {count} 個）")


DELETE_TOOL = Tool(
    name=DELETE_PROCEDURE,
    description=(
        f"名前で指した手順を消す。ない名前は procedure_not_found になる。{FAILED}"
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
