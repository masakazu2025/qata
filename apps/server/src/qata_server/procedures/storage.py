"""保存の振る舞い（service.py）が受ける、保存先の型。作りは store.py。"""

from __future__ import annotations

from typing import Protocol

from .model import Procedure, RenameResult, Summary
from .stored_calls import Snapshot


class ProcedureStore(Protocol):
    def insert(self, procedure: Procedure) -> bool: ...

    def get(self, name: str) -> Procedure | None: ...

    def snapshot(self) -> Snapshot: ...

    def summaries(self) -> list[Summary]: ...

    def replace(self, procedure: Procedure) -> bool: ...

    def rename(self, name: str, new_name: str) -> RenameResult: ...

    def remove(self, name: str) -> bool: ...
