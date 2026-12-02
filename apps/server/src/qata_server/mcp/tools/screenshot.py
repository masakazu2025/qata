"""ツール take_screenshot。図や表は docs/design/take-screenshot.md。

失敗は QataError を投げ、ツールの結果の形に変えるのは server.py の口が受け持つ。
"""

from __future__ import annotations

import base64
from typing import Any, Protocol

from mcp.types import CallToolResult, ImageContent, Tool

from ...operations.model import TAKE_SCREENSHOT, parse_screenshot_arguments
from . import register

TAKE_SCREENSHOT_TOOL = Tool(
    name=TAKE_SCREENSHOT,
    description=(
        "テストする端末の、全モニターを一枚に撮ったスクリーンショットを返す。"
        "撮れなかったときは、一行目にエラーの code、二行目から説明を書いた文字を返す。"
        "手順の再生中は、qata-agent を呼ばずに procedure_running で断る。"
    ),
    input_schema={"type": "object", "properties": {}, "additionalProperties": False},
)


class ScreenshotSource(Protocol):
    async def get_screenshot(self) -> bytes: ...


@register(TAKE_SCREENSHOT, lambda: TAKE_SCREENSHOT_TOOL)
async def take_screenshot(
    source: ScreenshotSource, arguments: dict[str, Any] | None
) -> CallToolResult:
    parse_screenshot_arguments(arguments)
    png = await source.get_screenshot()
    data = base64.b64encode(png).decode("ascii")
    return CallToolResult(
        content=[ImageContent(type="image", data=data, mime_type="image/png")]
    )
