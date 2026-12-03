"""service.py が受ける、保存先の型。作りは store.py。"""

from __future__ import annotations

from typing import Protocol

from .model import Looked, PositionTable, Query, VersionSummary


class PositionTableStore(Protocol):
    def add(self, table: PositionTable) -> int: ...

    def summaries(self) -> list[VersionSummary]: ...

    def look_up(self, query: Query) -> Looked: ...
