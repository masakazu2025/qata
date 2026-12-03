"""位置の表の振る舞い（読み込む・一覧する・引く）。

図や表は docs/design/position-tables.md。ファイルを読むのと保存は同期なので、
スレッドで呼ぶ（docs/adr/0023-position-table-storage.md）。
テストする端末は操作しないので、手順の再生中かどうかは見ない（PTBL-BUSY-01）。
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Collection
from typing import NamedTuple

import anyio.to_thread

from ..errors import Code, QataError
from .check import parse_table
from .file import read_table_file
from .model import Element, PositionTable, Query, VersionSummary
from .storage import PositionTableStore

logger = logging.getLogger(__name__)


class Imported(NamedTuple):
    table: PositionTable
    version: int


class Found(NamedTuple):
    version: int
    element: Element


class PositionTableService:
    def __init__(
        self,
        store: PositionTableStore,
        key_names: Callable[[], Collection[str]],
        read_file: Callable[[str], str] = read_table_file,
    ) -> None:
        self._store = store
        self._key_names = key_names
        self._read_file = read_file

    async def import_file(self, path: str) -> Imported:
        """読んで確かめ、その構成の次の版として保存する（PTBL-ORDER-02〜04）。"""
        imported = await anyio.to_thread.run_sync(self._import, path)
        # 出すのは構成の名前と版の番号だけ（PTBL-LOG-01）
        logger.info(
            "位置の表を読み込んだ（構成 %s の版 %d）",
            imported.table.configuration,
            imported.version,
        )
        return imported

    def _import(self, path: str) -> Imported:
        table = parse_table(self._read_file(path), self._key_names())
        return Imported(table, self._store.add(table))

    async def list(self) -> list[VersionSummary]:
        return await anyio.to_thread.run_sync(self._store.summaries)

    async def look_up(self, query: Query) -> Found:
        """引く。ないときは、当たったところまでを説明に書いて投げる（PTBL-FIND）。"""
        looked = await anyio.to_thread.run_sync(self._store.look_up, query)
        configuration = f"構成 {query.configuration}"
        if looked.version is None:
            asked = "" if query.version is None else f" の版 {query.version}"
            raise QataError(
                Code.POSITION_TABLE_NOT_FOUND,
                f"{configuration}{asked} の位置の表がない",
            )
        version = f"{configuration} の版 {looked.version}"
        if not looked.has_screen_state:
            raise QataError(
                Code.SCREEN_STATE_NOT_FOUND,
                f"{version} に、画面の状態 {query.screen_state} がない",
            )
        if looked.element is None:
            raise QataError(
                Code.ELEMENT_NOT_FOUND,
                f"{version} の画面の状態 {query.screen_state} に、"
                f"UI 要素 {query.element} がない",
            )
        return Found(looked.version, looked.element)
