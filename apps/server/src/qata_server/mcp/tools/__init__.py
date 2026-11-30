"""MCP のツールと、ツールの登録の表（docs/adr/0013-tool-registry.md）。

ツールのファイル（このフォルダの <組>.py）は、ツールの関数に @register を付けて、
自分を表に登録する。load_tools() がフォルダのファイルを並べて import し、表を返す。
"""

from __future__ import annotations

import importlib
import pkgutil
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from mcp.types import CallToolResult, Tool

# ツールの関数：中身（qata-agent など）と引数を受け、結果を返すか QataError を投げる。
# 中身の型は、ツールのファイルが自分の Protocol で書く。表は知らない
Handler = Callable[[Any, dict[str, Any] | None], Awaitable[CallToolResult]]


@dataclass(frozen=True)
class Entry:
    describe: Callable[[], Tool]
    call: Handler


_TABLE: dict[str, Entry] = {}


def register(name: str, describe: Callable[[], Tool]) -> Callable[[Handler], Handler]:
    """ツールの関数を、名前と、ツールの形を返す関数と一緒に表に入れる。"""

    def add(call: Handler) -> Handler:
        if name in _TABLE:
            raise ValueError(f"ツールの名前が重なっている：{name}")
        _TABLE[name] = Entry(describe, call)
        return call

    return add


def load_tools() -> dict[str, Entry]:
    """このフォルダのツールのファイルをすべて import し、名前の順の表を返す。"""
    for module in pkgutil.iter_modules(__path__):
        importlib.import_module(f"{__name__}.{module.name}")
    return dict(sorted(_TABLE.items()))
