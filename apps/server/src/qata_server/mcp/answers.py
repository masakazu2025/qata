"""qata-agent の結果と例外を、MCP の結果に変える。機能ごとの変え方は持たない。"""

from __future__ import annotations

import json
from typing import Any, cast

from mcp.types import CallToolResult, ImageContent, TextContent

from qata_server.agent.model import is_image
from qata_server.errors import to_text


def _block(value: object) -> ImageContent | TextContent:
    if is_image(value):
        image = cast("dict[str, Any]", value)
        return ImageContent(
            type="image", mime_type=image["mime_type"], data=image["data"]
        )
    return TextContent(
        type="text", text=json.dumps(value, ensure_ascii=False, indent=2)
    )


def success(result: object) -> CallToolResult:
    """画像は MCP の画像に、それ以外は JSON の文字にする。配列は要素ごと。"""
    items = cast("list[object]", result) if isinstance(result, list) else [result]
    return CallToolResult(content=[_block(item) for item in items])


def failure(error: Exception) -> CallToolResult:
    return CallToolResult(
        content=[TextContent(type="text", text=to_text(error))], is_error=True
    )
