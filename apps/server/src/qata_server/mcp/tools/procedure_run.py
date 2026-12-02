"""手順を再生するツール run_procedure。

図や表は docs/design/procedure-run.md と docs/design/procedure-values.md。

引数を確かめてから、中身（ProcedureService）に再生させ、結果の文字と撮った画像を返す。
止まったときは QataError(procedure_step_failed) が投げられ、server.py の口が結果にする。
"""

from __future__ import annotations

import base64
from collections.abc import Mapping
from typing import Any, Protocol

from mcp.types import CallToolResult, ContentBlock, ImageContent, TextContent, Tool

from ...procedures.lookup import parse_run_arguments
from ...procedures.model import RunResult
from ...procedures.value_schema import RUN_SCHEMA
from . import register

RUN_PROCEDURE = "run_procedure"

RUN_TOOL = Tool(
    name=RUN_PROCEDURE,
    description=(
        "名前で指した手順を再生する。中の操作を先頭から順に実行し、"
        "失敗したらそこで止める。途中で止まったときは、それまでの操作は"
        "実行済みで、元に戻さない（procedure_step_failed になり、一行目に code、"
        "二行目に何番目のどの操作でどの code で止まったかを書く）。"
        "最後まで実行できたときは、先頭に文字、そのあとに手順の中の "
        "take_screenshot で撮った画像を撮った順に返す。"
        "ない名前は procedure_not_found になる。"
        "パラメータ（parameters）のある手順は、values に、パラメータの名前をキーにして"
        "値（文字か整数）を渡す。足りない・余る・種類が違うときは、"
        "一つも実行せずに procedure_values_mismatch になる。"
        "手順の中の参照は、渡した値に置き換えてから確かめて実行する。"
        "手順の再生中は、再生を始めずに procedure_running で断る（ない名前でも）。"
        "手順の中の wait に来たら、決めた時間だけ待ってから次の操作に進む。"
        "call_procedure に来たら、呼ばれる手順の操作を先頭から順に実行してから"
        "次の操作に進む"
        "（始めに、呼び出しをたどって届く手順もすべて一度だけ読み、すべてを確かめてから再生する。"
        "呼ばれる手順の中で止まったときは、二行目に呼び出しの道筋を書く）。"
        "再生の途中で呼ぶ側が切れたり取り消したりしたら、次の操作に進まずに止める。"
    ),
    input_schema=RUN_SCHEMA,
)


class ProcedureRunner(Protocol):
    async def run(
        self, name: str, values: Mapping[str, Any] | None = None
    ) -> RunResult: ...


class RunBackend(Protocol):
    @property
    def procedures(self) -> ProcedureRunner: ...


@register(RUN_PROCEDURE, lambda: RUN_TOOL)
async def run_procedure(
    backend: RunBackend, arguments: dict[str, Any] | None
) -> CallToolResult:
    name, values = parse_run_arguments(RUN_PROCEDURE, arguments)
    result = await backend.procedures.run(name, values)
    text = f"手順 {result.name} を再生した（操作 {result.operation_count} 個）"
    content: list[ContentBlock] = [TextContent(type="text", text=text)]
    content.extend(
        ImageContent(
            type="image",
            data=base64.b64encode(png).decode("ascii"),
            mime_type="image/png",
        )
        for png in result.images
    )
    return CallToolResult(content=content)
