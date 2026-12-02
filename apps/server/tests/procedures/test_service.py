"""手順の保存の振る舞い。図や表は docs/design/procedures.md（PROC-STATE）と
procedure-store.md（STORE-DATA）。"""

from __future__ import annotations

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.exc import StatementError

from qata_server.db import open_database
from qata_server.errors import Code, QataError
from qata_server.procedures.model import Procedure
from qata_server.procedures.service import not_found
from qata_server.procedures.store import SqlProcedureStore

from .fakes import OPS, make_service, make_store, procedure

pytestmark = pytest.mark.anyio


async def code_of(awaitable: object) -> QataError:
    with pytest.raises(QataError) as info:
        await awaitable  # type: ignore[misc]
    return info.value


async def test_create_then_get():
    """PROC-STATE-01、PROC-STATE-04、PROC-SEQ-01：作ると、同じ中身で読める。"""
    service = make_service()
    await service.create(procedure("a"))
    assert await service.get("a") == procedure("a")


async def test_create_twice_keeps_first():
    """PROC-STATE-02、PROC-CAUSE-03、PROC-SEQ-02：同じ名前は断り、前の中身のまま。"""
    service = make_service()
    await service.create(procedure("a"))
    error = await code_of(service.create(Procedure("a", None, tuple(OPS[:1]))))
    assert error.code == Code.PROCEDURE_ALREADY_EXISTS
    assert error.message == "手順 a がもうある"
    assert await service.get("a") == procedure("a")


async def test_missing_name_is_not_found():
    """PROC-STATE-03、PROC-STATE-05、PROC-STATE-07、PROC-CAUSE-02：ない名前。"""
    service = make_service()
    for call in (
        service.get("a"),
        service.update(procedure("a")),
        service.delete("a"),
    ):
        error = await code_of(call)
        assert error.code == Code.PROCEDURE_NOT_FOUND
        assert error.message == "手順 a がない"
    assert await service.list() == []


async def test_update_replaces_everything():
    """PROC-STATE-06：説明と操作の並びを丸ごと置き換える。説明を省くと説明なしになる。"""
    service = make_service()
    await service.create(procedure("a"))
    await service.update(Procedure("a", None, tuple(OPS[1:])))
    assert await service.get("a") == Procedure("a", None, tuple(OPS[1:]))


async def test_delete():
    """PROC-STATE-08：消すと、ない状態になる。"""
    service = make_service()
    await service.create(procedure("a"))
    await service.delete("a")
    assert await service.list() == []
    assert (await code_of(service.get("a"))).code == Code.PROCEDURE_NOT_FOUND


async def test_list_is_sorted_by_code_point():
    """PROC-STATE-09、PROC-STATE-10、STORE-DATA-07：名前のコードポイントの順。"""
    service = make_service()
    assert await service.list() == []
    for name in ["b", "B", "あ", "a", "Z"]:
        await service.create(procedure(name))
    assert [one.name for one in await service.list()] == ["B", "Z", "a", "b", "あ"]
    first = (await service.list())[0]
    assert (first.description, first.operation_count) == ("説明", 3)


async def test_missing_description_is_listed_as_empty():
    """PROC-STATE-10：説明のないものは、空の文字で一覧する。"""
    service = make_service()
    await service.create(Procedure("a", None, tuple(OPS)))
    assert (await service.list())[0].description == ""


async def test_names_are_compared_as_written():
    """PROC-RANGE-03：大文字と小文字、正規化の違いは、別の名前。"""
    service = make_service()
    for name in ["a", "A", "é", "é"]:
        await service.create(procedure(name))
    assert len(await service.list()) == 4


async def test_same_name_created_at_once_keeps_one():
    """PROC-STATE-11、STORE-DATA-05：同時に作ると、片方だけが残る。"""
    import anyio

    service = make_service()
    errors: list[QataError] = []

    async def create() -> None:
        try:
            await service.create(procedure("a"))
        except QataError as exc:
            errors.append(exc)

    async with anyio.create_task_group() as group:
        for _ in range(4):
            group.start_soon(create)
    assert len(errors) == 3
    assert {e.code for e in errors} == {Code.PROCEDURE_ALREADY_EXISTS}
    assert len(await service.list()) == 1


def test_not_found_does_not_echo_invalid_names():
    """PROC-RANGE-07、PROC-ARGS-19：決まりに合わない名前は、説明に載せない。"""
    error = not_found("line\nbreak")
    assert error.code == Code.PROCEDURE_NOT_FOUND
    assert "break" not in error.message
    assert "\n" not in error.message


async def test_operations_keep_order_and_values():
    """STORE-DATA-02、STORE-DATA-03：操作の並びは、順と中身のまま戻り、説明なしと空は区別する。"""
    service = make_service()
    await service.create(Procedure("none", None, tuple(OPS)))
    await service.create(Procedure("empty", "", tuple(reversed(OPS))))
    assert (await service.get("none")).description is None
    got = await service.get("empty")
    assert got.description == ""
    assert list(got.operations) == list(reversed(OPS))


def test_reopen_keeps_procedures(tmp_path: object):
    """STORE-DATA-04：閉じて開き直しても、同じ中身。"""
    from pathlib import Path

    path = Path(str(tmp_path)) / "d" / "x.db"
    first = open_database(path)
    assert SqlProcedureStore(first).insert(procedure("a"))
    first.dispose()
    again = SqlProcedureStore(open_database(path))
    assert again.get("a") == procedure("a")
    assert [one.name for one in again.summaries()] == ["a"]


class BrokenStore:
    """書けない・読めない保存先の偽物。"""

    def insert(self, procedure: Procedure) -> bool:
        raise OSError("disk full")

    def get(self, name: str) -> Procedure | None:
        raise ValueError("形が違う")

    def summaries(self) -> list[object]:
        raise ValueError("形が違う")

    def snapshot(self) -> object:
        raise ValueError("形が違う")

    def replace(self, procedure: Procedure) -> bool:
        raise OSError("disk full")

    def remove(self, name: str) -> bool:
        raise OSError("disk full")


async def test_store_failures_are_not_qata_errors():
    """PROC-SEQ-04、PROC-CAUSE-04、PROC-CAUSE-05、PROC-CAUSE-06"""
    service = make_service(store=BrokenStore())
    for call in (
        service.create(procedure("a")),
        service.get("a"),
        service.list(),
        service.update(procedure("a")),
        service.delete("a"),
    ):
        with pytest.raises((OSError, ValueError)):
            await call


def test_failed_write_leaves_nothing():
    """STORE-DATA-06：書きかけを残さない。"""
    store = make_store()
    bad = Procedure("a", None, ({"operation": "x", "arguments": {1, 2}},))  # type: ignore[dict-item]
    with pytest.raises(StatementError):
        store.insert(bad)
    assert store.summaries() == []


def test_corrupt_row_is_value_error():
    """PROC-CAUSE-05：保存した操作の並びの形が違うと、読めない。"""
    engine = open_database(None)
    with engine.begin() as connection:
        connection.execute(
            text(
                "insert into procedures (id, name, description, operations)"
                " values ('id1', 'a', null, '\"x\"')"
            )
        )
    store = SqlProcedureStore(engine)
    with pytest.raises(ValueError, match="形が違う"):
        store.get("a")


def store_id(store: SqlProcedureStore, name: str) -> str:
    from sqlalchemy import select
    from sqlalchemy.orm import Session

    from qata_server.procedures.store import ProcedureRow

    engine: Engine = store._engine  # pyright: ignore[reportPrivateUsage]  # テストだけが中を見る
    with Session(engine) as session:
        row = session.scalars(
            select(ProcedureRow).where(ProcedureRow.name == name)
        ).one()
        return row.id


async def test_rename_keeps_content_and_id():
    """PROC-STATE-13、STORE-DATA-08：名前だけを直し、中身と id は変えない。"""
    store = make_store()
    service = make_service(store=store)
    await service.create(procedure("a"))
    before = store_id(store, "a")
    await service.rename("a", "b")
    assert await service.get("b") == procedure("b")
    assert (await code_of(service.get("a"))).code == Code.PROCEDURE_NOT_FOUND
    assert store_id(store, "b") == before
    await service.update(procedure("b", OPS[:1]))
    assert store_id(store, "b") == before


async def test_recreate_gets_another_id():
    """STORE-DATA-08：消して同じ名前で作り直すと、別の id になる。"""
    store = make_store()
    service = make_service(store=store)
    await service.create(procedure("a"))
    first = store_id(store, "a")
    await service.delete("a")
    await service.create(procedure("a"))
    assert store_id(store, "a") != first


async def test_rename_to_same_name_changes_nothing():
    """PROC-STATE-14：同じ名前なら、何も変えずに成功する。"""
    service = make_service()
    await service.create(procedure("a"))
    await service.rename("a", "a")
    assert await service.get("a") == procedure("a")


async def test_rename_missing_and_taken():
    """PROC-STATE-12、PROC-STATE-15：ない名前・新しい名前がもうある。どちらも変えない。"""
    service = make_service()
    error = await code_of(service.rename("a", "b"))
    assert (error.code, error.message) == (Code.PROCEDURE_NOT_FOUND, "手順 a がない")
    await service.create(procedure("a"))
    await service.create(procedure("b", OPS[:1]))
    taken = await code_of(service.rename("a", "b"))
    assert (taken.code, taken.message) == (
        Code.PROCEDURE_ALREADY_EXISTS,
        "手順 b がもうある",
    )
    assert await service.get("a") == procedure("a")
    assert (await service.get("b")).operations == tuple(OPS[:1])
    same = await code_of(service.rename("zz", "zz"))
    assert same.code == Code.PROCEDURE_NOT_FOUND
