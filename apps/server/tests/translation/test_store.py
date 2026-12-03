"""版と保存。図や表は docs/design/position-tables.md の PTBL-VER。"""

from __future__ import annotations

from collections.abc import Callable, Generator, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import anyio
import pytest
from sqlalchemy import Engine, event

from qata_server.db import open_database
from qata_server.db.lock import engine_lock
from qata_server.errors import QataError
from qata_server.operations.key_names import key_names
from qata_server.procedures.store import SqlProcedureStore
from qata_server.translation.check import parse_table
from qata_server.translation.model import PositionTable, Query
from qata_server.translation.service import PositionTableService
from qata_server.translation.store import SqlPositionTableStore

from .fakes import Files, as_text, example

pytestmark = pytest.mark.anyio


def table(configuration: str = "sample-config-a", x: int = 100) -> PositionTable:
    document = example()
    document["configuration"] = configuration
    document["screen_states"][0]["elements"][0]["position"]["x"] = x
    return parse_table(as_text(document), key_names())


def ok_x(store: SqlPositionTableStore, version: int | None = None) -> int:
    looked = store.look_up(Query("sample-config-a", "menu", "ok", version))
    assert looked.element is not None
    assert looked.element.position is not None
    return looked.element.position[0]


def versions(store: SqlPositionTableStore) -> list[tuple[str, int]]:
    return sorted((s.configuration, s.version) for s in store.summaries())


@pytest.fixture
def db_file(tmp_path: Path) -> Path:
    return tmp_path / "tables.db"


@pytest.fixture
def engine(db_file: Path) -> Iterator[Engine]:
    found = open_database(db_file)
    yield found
    found.dispose()


def test_versions_count_per_configuration(engine: Engine):
    """PTBL-VER-01、PTBL-VER-02、PTBL-VER-03：構成ごとに 1 から。前の版は残る。"""
    store = SqlPositionTableStore(engine)
    assert store.add(table()) == 1
    assert store.add(table()) == 2  # 同じ中身でも新しい版
    assert store.add(table("sample-config-b")) == 1
    assert store.add(table(x=110)) == 3
    assert [ok_x(store, n) for n in (1, 2, 3)] == [100, 100, 110]
    assert ok_x(store) == 110


async def test_failed_import_uses_no_number(engine: Engine, tmp_path: Path):
    """PTBL-VER-04、PTBL-ORDER-03：読み込めなければ、保存せず番号も使わない。"""
    store = SqlPositionTableStore(engine)
    files = Files(tmp_path)
    service = PositionTableService(store, key_names, files)
    broken = example()
    broken["screen_states"][1]["name"] = "menu"
    for path in (
        files.put("broken.json", broken),
        files.put("sjis.json", "見本".encode("shift_jis")),
        "C:\\sample\\none.json",
    ):
        with pytest.raises(QataError):
            await service.import_file(path)
    assert versions(store) == []
    imported = await service.import_file(files.put("a.json", example()))
    assert imported.version == 1


@contextmanager
def while_saving_elements(engine: Engine, hook: Callable[[], None]) -> Generator[None]:
    """版の行を入れたあと、UI 要素を入れる直前に hook を呼ぶ。"""

    def before(_connection: Any, _cursor: Any, statement: str, *_rest: Any) -> None:
        if statement.startswith("INSERT INTO position_table_elements"):
            hook()

    event.listen(engine, "before_cursor_execute", before)
    try:
        yield
    finally:
        event.remove(engine, "before_cursor_execute", before)


def test_failure_while_saving_leaves_nothing(engine: Engine):
    """PTBL-VER-05：保存の途中で失敗すると、書きかけも番号も残らない。"""
    store = SqlPositionTableStore(engine)
    store.add(table())

    def fail() -> None:
        raise RuntimeError("disk")

    with while_saving_elements(engine, fail), pytest.raises(RuntimeError):
        store.add(table(x=110))
    assert versions(store) == [("sample-config-a", 1)]
    assert ok_x(store) == 100
    assert store.add(table(x=120)) == 2


def test_reader_sees_only_whole_versions(engine: Engine, db_file: Path):
    """PTBL-VER-07：保存している間に別の接続で引くと、前の版だけが見える。"""
    store = SqlPositionTableStore(engine)
    store.add(table())
    other = open_database(db_file)
    reader = SqlPositionTableStore(other)
    seen: list[tuple[list[tuple[str, int]], int]] = []

    def read() -> None:
        seen.append((versions(reader), ok_x(reader)))

    with while_saving_elements(engine, read):
        store.add(table(x=110))
    assert seen == [([("sample-config-a", 1)], 100)]
    assert ok_x(reader) == 110
    other.dispose()


@pytest.mark.parametrize("memory", [False, True], ids=["file", "memory"])
async def test_concurrent_imports(db_file: Path, tmp_path: Path, memory: bool):
    """PTBL-VER-06：同時に読み込んでも、番号は重ならず抜けない。"""
    engine = open_database(None if memory else db_file)
    store = SqlPositionTableStore(engine)
    files = Files(tmp_path)
    service = PositionTableService(store, key_names, files)
    path = files.put("a.json", example())
    got: list[int] = []

    async def one() -> None:
        got.append((await service.import_file(path)).version)

    async with anyio.create_task_group() as group:
        for _ in range(20):
            group.start_soon(one)
    assert sorted(got) == list(range(1, 21))
    assert versions(store) == [("sample-config-a", n) for n in range(1, 21)]
    engine.dispose()


def test_one_lock_for_one_database(engine: Engine):
    """PTBL-VER-06：手順の保存と同じ保存先では、同じ鍵を使う。"""
    procedures = SqlProcedureStore(engine)
    SqlPositionTableStore(engine)
    assert procedures.lock is engine_lock(engine)


def test_survives_reopening(db_file: Path, tmp_path: Path):
    """PTBL-VER-08、PTBL-VER-09：開き直しても残り、元のファイルに左右されない。"""
    files = Files(tmp_path)
    engine = open_database(db_file)
    service = PositionTableService(SqlPositionTableStore(engine), key_names, files)
    path = files.put("a.json", example())
    anyio.run(service.import_file, path)
    engine.dispose()
    files.put("a.json", b"changed")
    again = open_database(db_file)
    store = SqlPositionTableStore(again)
    assert versions(store) == [("sample-config-a", 1)]
    assert ok_x(store) == 100
    again.dispose()


def test_large_positions_are_kept(engine: Engine):
    """PTBL-RANGE-04：画面の位置の大きさに、上の限りはない。"""
    store = SqlPositionTableStore(engine)
    store.add(table(x=10**30))
    assert ok_x(store) == 10**30
