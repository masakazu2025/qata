"""位置の表のツール（読み込む・一覧する・引く）。

import_position_table・list_position_tables・look_up_position_table。
図や表は docs/design/position-tables.md。引数を確かめてから、中身
（PositionTableService）を呼ぶ。失敗は QataError を投げ、ツールの結果の形に
変えるのは server.py が受け持つ。再生中でも断らない。
"""

from __future__ import annotations

from typing import Any, Protocol

from mcp.types import CallToolResult, Tool

from ...procedures.lookup import parse_no_arguments
from ...procedures.schema import NO_ARGUMENTS_SCHEMA
from ...translation.arguments import parse_import_arguments, parse_look_up_arguments
from ...translation.model import Query, VersionSummary, found_document, list_document
from ...translation.schema import IMPORT_SCHEMA, LOOK_UP_SCHEMA
from ...translation.service import Found, Imported
from . import register
from .procedures import FAILED, json_text, text_result

IMPORT_POSITION_TABLE = "import_position_table"
LIST_POSITION_TABLES = "list_position_tables"
LOOK_UP_POSITION_TABLE = "look_up_position_table"


class PositionTableApi(Protocol):
    async def import_file(self, path: str) -> Imported: ...

    async def list(self) -> list[VersionSummary]: ...

    async def look_up(self, query: Query) -> Found: ...


class PositionTableBackend(Protocol):
    @property
    def position_tables(self) -> PositionTableApi: ...


IMPORT_TOOL = Tool(
    name=IMPORT_POSITION_TABLE,
    description=(
        "qata-server と同じ端末にある位置の表のファイル（JSON）を、場所を指して"
        "読み込み、構成の新しい版として保存する。位置の表は、画面の状態ごとの "
        "UI 要素の画面の位置とキーの名前で、形は position-table.schema.json。"
        "path は、ドライブ文字と :\\ か :/ で始まる絶対の場所。"
        f"{FAILED}"
    ),
    input_schema=IMPORT_SCHEMA,
)


@register(IMPORT_POSITION_TABLE, lambda: IMPORT_TOOL)
async def import_position_table(
    backend: PositionTableBackend, arguments: dict[str, Any] | None
) -> CallToolResult:
    path = parse_import_arguments(IMPORT_POSITION_TABLE, arguments)
    table, version = await backend.position_tables.import_file(path)
    states = len(table.screen_states)
    return text_result(
        f"位置の表 {table.configuration} の版 {version} を読み込んだ"
        f"（画面の状態 {states} 個、UI 要素 {table.element_count} 個）"
    )


LIST_TOOL = Tool(
    name=LIST_POSITION_TABLES,
    description=(
        "読み込んだ位置の表を、構成ごとに版の一覧で返す"
        '（JSON {"position_tables": [...]} の文字）。'
    ),
    input_schema=NO_ARGUMENTS_SCHEMA,
)


@register(LIST_POSITION_TABLES, lambda: LIST_TOOL)
async def list_position_tables(
    backend: PositionTableBackend, arguments: dict[str, Any] | None
) -> CallToolResult:
    parse_no_arguments(LIST_POSITION_TABLES, arguments)
    summaries = await backend.position_tables.list()
    return text_result(json_text(list_document(summaries)))


LOOK_UP_TOOL = Tool(
    name=LOOK_UP_POSITION_TABLE,
    description=(
        "構成・画面の状態・UI 要素の名前で位置の表を引き、画面の位置とキーの名前を"
        "返す。版を省けば一番新しい版を引く。position と key は、位置の表に書いた"
        f"ものだけを返す。{FAILED}"
    ),
    input_schema=LOOK_UP_SCHEMA,
)


@register(LOOK_UP_POSITION_TABLE, lambda: LOOK_UP_TOOL)
async def look_up_position_table(
    backend: PositionTableBackend, arguments: dict[str, Any] | None
) -> CallToolResult:
    query = parse_look_up_arguments(LOOK_UP_POSITION_TABLE, arguments)
    version, element = await backend.position_tables.look_up(query)
    return text_result(json_text(found_document(query, version, element)))
