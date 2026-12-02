"""手順を保存するツール create_procedure・list_procedures・update_procedure。

名前で指すツール（get・rename・delete）は procedure_by_name.py。

図や表は docs/design/procedures.md。引数を確かめてから、中身（ProcedureService）を呼ぶ。
失敗は QataError を投げ、ツールの結果の形に変えるのは server.py の口が受け持つ。
"""

from __future__ import annotations

import json
from typing import Any, Protocol

from mcp.types import CallToolResult, TextContent, Tool

from ...operations.key_names import key_names
from ...procedures.definition import parse_procedure
from ...procedures.lookup import parse_no_arguments
from ...procedures.model import Procedure, Summary
from ...procedures.schema import (
    NO_ARGUMENTS_SCHEMA,
    procedure_input_schema,
)
from . import register

CREATE_PROCEDURE = "create_procedure"
LIST_PROCEDURES = "list_procedures"
UPDATE_PROCEDURE = "update_procedure"

WRITABLE = (
    "手順に書ける操作は、take_screenshot（引数なし）、"
    "press_key（key：キーの名前）、tap_screen（x・y：画面の位置）と、"
    "wait（milliseconds：待つ時間。1〜60000 ミリ秒の整数）と、"
    "call_procedure（name：呼ぶ手順の名前）で、"
    "wait と call_procedure 以外の操作の名前と引数は同じ名前のツールと同じ。"
    "wait は同じ名前のツールのない手順の中だけの操作で、qata-agent を呼ばずに、"
    "少なくとも決めた時間だけ待ってから次の操作に進む。"
    "call_procedure も同じ名前のツールのない手順の中だけの操作で、"
    "保存したほかの手順を名前で呼び、その手順の操作を先頭から順に実行してから"
    "次の操作に進む（再生中の断りは通らない。呼ばれる手順の名前を直しても切れない）。"
    "parameters（省ける。{name, type, description} を 1〜20 個。"
    "type は string か integer）で、"
    "呼ばれるときに受け取る値を決められる。press_key の key（string）、"
    "tap_screen の x・y と wait の milliseconds（integer）には、値の代わりに"
    '参照 {"parameter": パラメータの名前} を書ける。'
    "call_procedure の values には、呼ぶ手順のパラメータの名前をキーにして、"
    "値か、この手順のパラメータの参照を書く。"
)
CALL_CHECKS = (
    "保存のときは、call_procedure で呼ぶ手順がないと procedure_not_found、"
    "呼び出しが循環すると procedure_call_cycle、呼び出しを展開した大きさが"
    "入れ子の深さ 5 段か実行する操作 1000 個を超えると procedure_too_large、"
    "call_procedure の values が呼ぶ手順の parameters と合わない"
    "（足りない・余る・種類が違う）と procedure_values_mismatch になり、保存しない。"
)
FAILED = "失敗したときは、一行目にエラーの code、二行目から説明を書いた文字を返す。"


class ProcedureApi(Protocol):
    async def create(self, procedure: Procedure) -> None: ...

    async def list(self) -> list[Summary]: ...

    async def get(self, name: str) -> Procedure: ...

    async def update(self, procedure: Procedure) -> None: ...

    async def rename(self, name: str, new_name: str) -> None: ...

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
            "ツールで手順を指すのは名前だけで、名前は rename_procedure で直せる。"
            f"{WRITABLE}"
            "同じ名前の手順がもうあるときは procedure_already_exists になる。"
            f"{CALL_CHECKS}{FAILED}"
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


def update_tool() -> Tool:
    return Tool(
        name=UPDATE_PROCEDURE,
        description=(
            "名前で指した手順の説明と操作の並びを、渡したもので置き換える。"
            "名前は変えない（名前は rename_procedure で直す）。"
            "description を省くと、説明のない手順になる"
            "（今の説明は残さない）。"
            f"{WRITABLE}ない名前は procedure_not_found になる。"
            f"{CALL_CHECKS}直す手順を呼んでいる手順も、直した後の中身で大きさを見る。{FAILED}"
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
