"""位置の表のテストで使う見本と、部品の組み立て。"""

from __future__ import annotations

import copy
import json
from pathlib import Path, PureWindowsPath
from typing import Any

from sqlalchemy import Engine

from qata_server.app import Backend
from qata_server.db import open_database
from qata_server.operations.key_names import key_names
from qata_server.translation.file import read_table_file
from qata_server.translation.service import PositionTableService
from qata_server.translation.store import SqlPositionTableStore

from ..procedures.fakes import FakeAgent, make_service

# 要件の「位置の表の形」の例
EXAMPLE: dict[str, Any] = {
    "configuration": "sample-config-a",
    "description": "見本の構成 A（標準のキーの割り当て）",
    "screen_states": [
        {
            "name": "menu",
            "elements": [
                {"name": "ok", "position": {"x": 100, "y": 200}, "key": "Enter"},
                {"name": "cancel", "key": "Escape"},
            ],
        },
        {
            "name": "input",
            "elements": [{"name": "ok", "position": {"x": 300, "y": 400}}],
        },
    ],
}


def example() -> dict[str, Any]:
    return copy.deepcopy(EXAMPLE)


def as_text(document: object) -> str:
    return json.dumps(document, ensure_ascii=False)


class Files:
    """場所は Windows の形で指し、中身は一時フォルダの同じ名前のファイルから読む。

    CI（Linux）でも、本物の読み方（read_table_file）を通すため。
    """

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.read: list[str] = []

    def __call__(self, path: str) -> str:
        self.read.append(path)
        return read_table_file(str(self.folder / PureWindowsPath(path).name))

    def put(self, name: str, content: object) -> str:
        """ファイルを置いて、ツールに渡す場所を返す。"""
        data = content if isinstance(content, bytes) else as_text(content).encode()
        (self.folder / name).write_bytes(data)
        return f"C:\\sample\\{name}"


def make_tables_backend(
    files: Files, engine: Engine | None = None
) -> tuple[Backend, FakeAgent]:
    agent = FakeAgent()
    engine = engine if engine is not None else open_database(None)
    tables = PositionTableService(SqlPositionTableStore(engine), key_names, files)
    return Backend(agent, make_service(agent), tables), agent
