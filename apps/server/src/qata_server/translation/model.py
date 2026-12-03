"""位置の表の値と、結果の形。I/O はしない。

図や表は docs/design/position-tables.md（PTBL-FORM）。
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

CONFIGURATION = "configuration"
DESCRIPTION = "description"
SCREEN_STATES = "screen_states"
SCREEN_STATE = "screen_state"
ELEMENTS = "elements"
ELEMENT = "element"
NAME = "name"
POSITION = "position"
KEY = "key"
VERSION = "version"
X = "x"
Y = "y"

MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_DESCRIPTION_CHARS = 500


@dataclass(frozen=True)
class Element:
    """UI 要素。position と key の少なくともどちらかを持つ。"""

    name: str
    position: tuple[int, int] | None = None
    key: str | None = None


@dataclass(frozen=True)
class ScreenState:
    name: str
    elements: tuple[Element, ...]


@dataclass(frozen=True)
class PositionTable:
    """読み込んだファイル一つ。description は、ないときは空の文字。"""

    configuration: str
    description: str
    screen_states: tuple[ScreenState, ...]

    @property
    def element_count(self) -> int:
        return sum(len(state.elements) for state in self.screen_states)


@dataclass(frozen=True)
class VersionSummary:
    configuration: str
    version: int
    description: str
    screen_state_count: int
    element_count: int


@dataclass(frozen=True)
class Query:
    """引くときに指すもの。version が None なら、一番新しい版。"""

    configuration: str
    screen_state: str
    element: str
    version: int | None = None


@dataclass(frozen=True)
class Looked:
    """保存先を引いた結果。version が None なら、指した構成か版がない。"""

    version: int | None
    has_screen_state: bool = False
    element: Element | None = None


def list_document(summaries: Sequence[VersionSummary]) -> dict[str, Any]:
    """構成は名前のコードポイントの順、版は番号の順（PTBL-FORM-02）。"""
    tables: dict[str, list[dict[str, Any]]] = {}
    for one in sorted(summaries, key=lambda s: (s.configuration, s.version)):
        tables.setdefault(one.configuration, []).append(
            {
                VERSION: one.version,
                DESCRIPTION: one.description,
                "screen_state_count": one.screen_state_count,
                "element_count": one.element_count,
            }
        )
    return {
        "position_tables": [
            {CONFIGURATION: name, "versions": versions}
            for name, versions in tables.items()
        ]
    }


def found_document(query: Query, version: int, element: Element) -> dict[str, Any]:
    """引けたときの中身。書いていない position・key は欄ごと出さない。"""
    document: dict[str, Any] = {
        CONFIGURATION: query.configuration,
        VERSION: version,
        SCREEN_STATE: query.screen_state,
        ELEMENT: query.element,
    }
    if element.position is not None:
        x, y = element.position
        document[POSITION] = {X: x, Y: y}
    if element.key is not None:
        document[KEY] = element.key
    return document
