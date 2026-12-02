"""操作のツール press_key・tap_screen。

図や表は docs/design/press-key.md と docs/design/tap-screen.md。
引数を確かめてから、qata-agent に押させる・タップさせる。失敗は QataError を投げ、
ツールの結果の形に変えるのは server.py の口が受け持つ。
"""

from __future__ import annotations

from typing import Any, Protocol

from mcp.types import CallToolResult, TextContent, Tool

from ...operations.key_names import key_names
from ...operations.model import (
    KEY,
    PRESS_KEY,
    TAP_SCREEN,
    X,
    Y,
    parse_key_arguments,
    parse_position_arguments,
)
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
            "手順の再生中は、qata-agent を呼ばずに procedure_running で断る。"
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


def tap_screen_tool() -> Tool:
    """ツールの形。inputSchema は契約の screen-position.schema.json と同じ。"""
    return Tool(
        name=TAP_SCREEN,
        description=(
            "テストする端末で、座標で指した画面の位置を一つタップする（触れて、すぐ離す）。"
            "座標は take_screenshot の画像の画素の位置で、左上が (0, 0)、"
            "x は右・y は下に増える。画像を縮めずに、実際の画素で数える。"
            "画面の外の位置は position_out_of_screen になる。"
            "タップできなかったときは、一行目にエラーの code、"
            "二行目から説明を書いた文字を返す。"
            "agent_timeout のときは、タップされたか分からない。"
            "呼び直すと、二回タップすることがある。"
            "手順の再生中は、qata-agent を呼ばずに procedure_running で断る。"
        ),
        input_schema={
            "type": "object",
            "properties": {
                X: {"type": "integer", "minimum": 0},
                Y: {"type": "integer", "minimum": 0},
            },
            "required": [X, Y],
            "additionalProperties": False,
        },
    )


class ScreenTapper(Protocol):
    async def tap(self, x: int, y: int) -> None: ...


@register(TAP_SCREEN, tap_screen_tool)
async def tap_screen(
    agent: ScreenTapper, arguments: dict[str, Any] | None
) -> CallToolResult:
    position = parse_position_arguments(arguments)
    await agent.tap(position.x, position.y)
    text = f"位置 ({position.x}, {position.y}) をタップした"
    return CallToolResult(content=[TextContent(type="text", text=text)])
