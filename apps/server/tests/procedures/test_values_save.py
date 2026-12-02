"""パラメータのある手順の保存。図や表は docs/design/procedure-values.md の VAL-SAVE。"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import anyio
import pytest
from sqlalchemy import Engine, text

from qata_server.db import open_database
from qata_server.errors import Code, QataError
from qata_server.procedures.parameters import Parameter
from qata_server.procedures.store import SqlProcedureStore

from .fakes import FakeAgent, FakeClock, make_service, make_store
from .test_calls import refused
from .values_fakes import call, declared, param, press, ref, wait

pytestmark = pytest.mark.anyio

W = declared("W", [wait(ref("ms"))], param("ms"))


async def with_w(store: Any = None) -> Any:
    service = make_service(store=store)
    await service.create(W)
    return service


async def names(service: Any) -> list[str]:
    return [one.name for one in await service.list()]


@pytest.mark.parametrize(
    ("values", "parameters", "detail"),
    [
        pytest.param(None, [], "足りない：ms", id="missing"),
        pytest.param({"ms": "a"}, [], "種類が違う：ms", id="type"),
        pytest.param(
            {"ms": ref("s")}, [param("s", "string")], "種類が違う：ms", id="reference"
        ),
        pytest.param({"ms": 1000, "x": 1}, [], "余る：x", id="extra"),
    ],
)
async def test_mismatched_call_is_not_saved(
    values: Any, parameters: list[dict[str, str]], detail: str
):
    """VAL-SAVE-01、VAL-SAVE-02、VAL-CAUSE-03：何番目の操作・呼ぶ手順・名前を言う。"""
    service = await with_w()
    procedure = declared("C", [wait(1), call("W", values)], *parameters)
    got = await refused(service.create(procedure))
    assert got.code == Code.PROCEDURE_VALUES_MISMATCH
    assert got.message == (
        "operations の 2 番目の操作："
        f"手順 W の parameters と values が合わない（{detail}）"
    )
    assert await names(service) == ["W"]


async def test_smallest_operation_number_is_reported():
    """VAL-SAVE-02：合わない呼び出しが二つなら、番号の小さいほう。"""
    service = await with_w()
    procedure = declared("C", [call("W"), call("W", {"x": 1})])
    got = await refused(service.create(procedure))
    assert got.message.startswith("operations の 1 番目の操作：")


async def test_check_order():
    """VAL-SAVE-01：already_exists → ない手順・循環 → values の順。保存しない。"""
    service = await with_w()
    await service.create(declared("C", [call("W", {"ms": 1})]))
    again = await refused(service.create(declared("C", [call("W")])))
    assert again.code == Code.PROCEDURE_ALREADY_EXISTS
    unknown = await refused(service.update(declared("Z", [call("W")])))
    assert unknown.code == Code.PROCEDURE_NOT_FOUND
    # 後ろの操作のない手順が、前の操作の合わない values より先
    missing = await refused(service.create(declared("D", [call("W"), call("none")])))
    assert missing.code == Code.PROCEDURE_NOT_FOUND
    cycle = await refused(service.update(declared("W", [call("C")])))
    assert cycle.code == Code.PROCEDURE_CALL_CYCLE
    before = await service.get("C")
    changed = await refused(service.update(declared("C", [call("W")])))
    assert changed.code == Code.PROCEDURE_VALUES_MISMATCH
    assert await service.get("C") == before


async def test_changing_callee_parameters_is_not_refused():
    """VAL-SAVE-03：呼ぶ側と合わなくなっても、呼ばれる手順は直せる。"""
    service = await with_w()
    await service.create(declared("C", [call("W", {"ms": 1})]))
    await service.update(declared("W", [wait(ref("delay"))], param("delay")))
    assert (await service.get("W")).parameters == (Parameter("delay", "integer"),)


async def test_concurrent_callee_update_and_caller_create():
    """VAL-SAVE-04：呼ぶ手順の確かめと保存の間に、呼ぶ先のパラメータは変わらない。"""
    service = await with_w()
    changed = declared("W", [wait(ref("delay"))], param("delay"))
    order: list[str] = []

    async def create() -> None:
        try:
            await service.create(declared("C", [call("W", {"ms": 1})]))
            order.append("saved")
        except QataError as exc:
            order.append(exc.code)

    async def update() -> None:
        await service.update(changed)
        order.append("updated")

    async with anyio.create_task_group() as tg:
        tg.start_soon(create)
        tg.start_soon(update)
    # 先に確かめたほうが最後まで終わる。直しが先なら、呼ぶ手順は合わずに断られる
    assert order in (["saved", "updated"], ["updated", "procedure_values_mismatch"])


async def test_get_returns_what_was_saved(tmp_path: Path):
    """VAL-SAVE-05、VAL-SAVE-07、VAL-SAVE-08：起動し直しても、名前を直しても同じ。"""
    path = tmp_path / "p.db"
    parameters = [
        {**param("s", "string"), "description": ""},
        param("n"),
        {**param("unused"), "description": "使わない"},
    ]
    caller = declared("C", [call("W", {"ms": ref("n")}), press(ref("s"))], *parameters)
    first = SqlProcedureStore(open_database(path))
    service = await with_w(first)
    await service.create(caller)
    await service.rename("W", "W2")
    again = make_service(store=SqlProcedureStore(open_database(path)))
    got = await again.get("C")
    assert [one.as_dict() for one in got.parameters] == parameters
    assert got.operations == (call("W2", {"ms": ref("n")}), press(ref("s")))
    assert [(s.name, s.operation_count) for s in await again.list()] == [
        ("C", 2),
        ("W2", 1),
    ]


async def test_update_without_parameters_removes_them():
    """VAL-SAVE-06、VAL-SAVE-05：parameters を省くと、パラメータのない手順になる。"""
    store = make_store()
    service = await with_w(store)
    await service.update(declared("W", [wait(1)]))
    assert (await service.get("W")).parameters == ()
    engine: Engine = store._engine  # pyright: ignore[reportPrivateUsage]  # テストだけが中を見る
    with engine.connect() as connection:
        column = connection.execute(text("select parameters from procedures"))
        assert column.scalar_one() is None  # JSON の null でなく NULL


async def test_values_are_kept_as_written():
    """VAL-SAVE-05：values を省いた呼び出しと {} は、書いたとおりに戻る。"""
    service = make_service()
    await service.create(declared("N", [wait(1)]))
    await service.create(declared("A", [call("N"), call("N", {})]))
    assert (await service.get("A")).operations == (call("N"), call("N", {}))


@pytest.mark.parametrize(
    "body", ["not json", "{}", "[]", '[{"name": "Bad", "type": "integer"}]']
)
async def test_unreadable_parameters(body: str, log_lines: Callable[[], list[str]]):
    """VAL-SAVE-09、VAL-CAUSE-07：parameters が壊れた手順は、読めない手順。"""
    store = make_store()
    service = make_service(FakeAgent(), store=store, clock=FakeClock())
    await service.create(W)
    await service.create(declared("X", [wait(1)]))
    engine: Engine = store._engine  # pyright: ignore[reportPrivateUsage]  # テストだけが中を見る
    with engine.begin() as connection:
        connection.execute(
            text("update procedures set parameters = :body where name = 'W'"),
            {"body": body},
        )
    assert (await service.run("X")).operation_count == 1
    with pytest.raises(ValueError, match="読めない"):
        await service.run("W", {"ms": 1})
    assert not service.playback.is_running
    with pytest.raises(ValueError):  # noqa: PT011  形の違いと JSON の誤りで文が違う
        await service.get("W")
    assert "保存先に読めない手順がある procedure=W" in "\n".join(log_lines())


async def test_refusal_is_logged(log_lines: Callable[[], list[str]]):
    """CALL-LOG-02：保存の確かめで断ったことを、code と手順の名前で出す。"""
    service = await with_w()
    await refused(service.create(declared("C", [call("W", {"ms": "secret-text"})])))
    logged = "\n".join(log_lines())
    assert "保存の確かめで断った procedure=C code=procedure_values_mismatch" in logged
    assert "secret-text" not in logged
