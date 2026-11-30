"""ツール press_key。図や表は docs/design/press-key.md。

引数を確かめてから、qata-agent に押させる。失敗は QataError を投げ、
ツールの結果の形に変えるのは server.py の口が受け持つ。
"""

from __future__ import annotations

from typing import Any, Protocol

from mcp.types import CallToolResult, TextContent, Tool

from ...operations.key_names import key_names
from ...operations.model import KEY, PRESS_KEY, parse_key_arguments
from . import register


def press_key_tool() -> Tool:
    """ツールの形。enum は契約の一覧（docs/adr/0012-key-names-from-contract.md）。"""
    return Tool(
        name=PRESS_KEY,
        description=(
            "テストする端末で、名前で指したキーを一つ押して、すぐ離す。"
            "キーは、そのときキーボードのフォーカスがあるところに届く。"
            "キーの名前は W3C の KeyboardEvent.code の値"
            "（KeyA・Digit1・Enter・F5 など）で、大文字と小文字を区別する。"
            "押せなかったときは、一行目にエラーの code、"
            "二行目から説明を書いた文字を返す。"
            "agent_timeout のときは、キーが押されたか分からない。"
        ),
        input_schema={
            "type": "object",
            "properties": {KEY: {"type": "string", "enum": list(key_names())}},
            "required": [KEY],
            "additionalProperties": False,
        },
    )


class KeyPresser(Protocol):
    async def press_key(self, key: str) -> None: ...


@register(PRESS_KEY, press_key_tool)
async def press_key(
    agent: KeyPresser, arguments: dict[str, Any] | None
) -> CallToolResult:
    key = parse_key_arguments(arguments, key_names())
    await agent.press_key(key)
    text = f"キー {key} を押した"
    return CallToolResult(content=[TextContent(type="text", text=text)])
