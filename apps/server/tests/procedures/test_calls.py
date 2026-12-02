"""手順の中の呼び出し（保存・消す）。図や表は docs/design/procedure-call.md。"""

from __future__ import annotations

from typing import Any

import anyio
import pytest

from qata_server.errors import Code, QataError
from qata_server.operations.key_names import key_names
from qata_server.procedures.definition import parse_procedure
from qata_server.procedures.model import Procedure
from qata_server.procedures.service import ProcedureService

from .fakes import make_service

pytestmark = pytest.mark.anyio

WAIT: dict[str, Any] = {"operation": "wait", "arguments": {"milliseconds": 1}}


def call(name: str) -> dict[str, Any]:
    return {"operation": "call_procedure", "arguments": {"name": name}}


def proc(name: str, *operations: dict[str, Any]) -> Procedure:
    return Procedure(name, None, operations)


async def refused(awaitable: Any) -> QataError:
    with pytest.raises(QataError) as info:
        await awaitable
    return info.value


async def chain(service: ProcedureService, size: int) -> None:
    """P{size} は wait だけ、P{n} は P{n+1} を呼ぶ。P{size} から順に保存する。"""
    await service.create(proc(f"P{size}", WAIT))
    for number in range(size - 1, 0, -1):
        await service.create(proc(f"P{number}", call(f"P{number + 1}")))


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        pytest.param({"name": "b", "x": 1}, "取らない引数", id="CALL-ARGS-01"),
        pytest.param({}, "引数 name が要る", id="CALL-ARGS-02"),
        pytest.param({"name": 1}, "name は、文字で渡す", id="CALL-ARGS-03"),
        pytest.param({"name": ""}, "1〜64 文字", id="CALL-ARGS-04"),
        pytest.param({"name": "a/b"}, "1〜64 文字", id="CALL-ARGS-04-slash"),
        pytest.param({"name": "あ" * 65}, "1〜64 文字", id="CALL-ARGS-04-long"),
    ],
)
def test_call_arguments_are_checked(arguments: dict[str, Any], message: str):
    """CALL-ARGS-01、CALL-ARGS-02、CALL-ARGS-03、CALL-ARGS-04"""
    operation = {"operation": "call_procedure", "arguments": arguments}
    with pytest.raises(QataError) as info:
        parse_procedure(
            "create_procedure", {"name": "n", "operations": [operation]}, key_names()
        )
    assert info.value.code == Code.INVALID_ARGUMENTS
    assert info.value.message.startswith("operations の 1 番目の操作：")
    assert message in info.value.message


async def test_save_and_count_operations():
    """CALL-ARGS-05、CALL-CHECK-07、CALL-RANGE-03：呼び出しも一つと数え、呼ばれる手順の中は数えない。"""
    service = make_service()
    await service.create(proc("B", WAIT, WAIT, WAIT))
    await service.create(proc("A", call("B"), WAIT))
    assert [(s.name, s.operation_count) for s in await service.list()] == [
        ("A", 2),
        ("B", 3),
    ]
    assert (await service.get("A")).operations == (call("B"), WAIT)


async def test_missing_callee_names_smallest_operation():
    """CALL-CHECK-01、CALL-CAUSE-01"""
    service = make_service()
    await service.create(proc("B", WAIT))
    got = await refused(service.create(proc("A", call("B"), call("x"), call("y"))))
    assert got.code == Code.PROCEDURE_NOT_FOUND
    assert got.message == "operations の 2 番目の操作：呼ぶ手順 x がない"
    assert [one.name for one in await service.list()] == ["B"]


async def test_self_call_is_a_cycle_for_create_and_update():
    """CALL-CHECK-02、CALL-CAUSE-02：自分を呼ぶのは、create でも update でも循環。"""
    service = make_service()
    got = await refused(service.create(proc("A", WAIT, call("A"))))
    assert got.code == Code.PROCEDURE_CALL_CYCLE
    assert got.message == "operations の 2 番目の操作：呼び出しが循環する：A → A"
    await service.create(proc("A", WAIT))
    got = await refused(service.update(proc("A", call("A"))))
    assert got.code == Code.PROCEDURE_CALL_CYCLE
    assert (await service.get("A")).operations == (WAIT,)


async def test_indirect_cycle_keeps_the_stored_procedure():
    """CALL-CHECK-02：A が B を呼ぶとき、B が A を呼ぶ直しは循環。B は変わらない。"""
    service = make_service()
    await service.create(proc("B", WAIT))
    await service.create(proc("A", call("B")))
    got = await refused(service.update(proc("B", call("A"))))
    assert got.code == Code.PROCEDURE_CALL_CYCLE
    assert got.message.endswith("呼び出しが循環する：B → A → B")
    assert (await service.get("B")).operations == (WAIT,)


async def test_depth_five_is_saved_and_six_is_refused():
    """CALL-RANGE-01、CALL-CHECK-03、CALL-CAUSE-03"""
    service = make_service()
    await chain(service, 5)  # P1〜P5：5 段
    await service.create(proc("Q6", WAIT))
    got = await refused(service.update(proc("P5", call("Q6"))))
    assert got.code == Code.PROCEDURE_TOO_LARGE
    assert got.message == "手順 P1 を展開すると、入れ子の深さが 6 段になる（5 段まで）"
    assert (await service.get("P5")).operations == (WAIT,)


async def test_new_sixth_level_is_refused_on_create():
    """CALL-CHECK-03：6 段になる手順は、create でも保存しない（5 段は保存できる）。"""
    service = make_service()
    await chain(service, 5)
    got = await refused(service.create(proc("T", call("P1"))))
    assert got.code == Code.PROCEDURE_TOO_LARGE
    assert got.message == "手順 T を展開すると、入れ子の深さが 6 段になる（5 段まで）"
    await service.create(proc("T2", call("P2")))  # 5 段は保存できる


async def test_operation_count_limit():
    """CALL-RANGE-02、CALL-CHECK-04：同じ手順を何度も呼べば、その回数分を数える。"""
    service = make_service()
    await service.create(proc("Q", *[WAIT] * 100))
    await service.create(proc("R10", *[call("Q")] * 10))
    over = await refused(service.create(proc("R1001", *[call("Q")] * 10, WAIT)))
    assert over.code == Code.PROCEDURE_TOO_LARGE
    assert "1001 個になる" in over.message
    got = await refused(service.create(proc("R11", *[call("Q")] * 11)))
    assert got.code == Code.PROCEDURE_TOO_LARGE
    assert (
        got.message
        == "手順 R11 を展開すると、実行する操作が 1100 個になる（1000 個まで）"
    )


async def test_update_checks_callers_of_the_updated_procedure():
    """CALL-CHECK-05：直す手順を呼んでいる手順が、直した後に大きすぎるなら、保存しない。"""
    service = make_service()
    await service.create(proc("Q", WAIT))
    await service.create(proc("R", *[call("Q")] * 11))
    await service.create(proc("S", call("R")))
    got = await refused(service.update(proc("Q", *[WAIT] * 100)))
    assert got.code == Code.PROCEDURE_TOO_LARGE
    assert got.message.startswith("手順 R を展開すると、実行する操作が 1100 個")
    assert (await service.get("Q")).operations == (WAIT,)


async def test_already_exists_comes_before_call_checks():
    """CALL-CHECK-06"""
    service = make_service()
    await service.create(proc("A", WAIT))
    got = await refused(service.create(proc("A", call("A"))))
    assert got.code == Code.PROCEDURE_ALREADY_EXISTS


async def test_concurrent_updates_make_only_one_call():
    """CALL-SAVE-01：A→B と B→A を同時に直すと、片方だけが保存され、もう片方は循環。"""
    service = make_service()
    await service.create(proc("A", WAIT))
    await service.create(proc("B", WAIT))
    outcomes: list[object] = []

    async def update(procedure: Procedure) -> None:
        try:
            await service.update(procedure)
            outcomes.append("ok")
        except QataError as exc:
            outcomes.append(exc.code)

    async with anyio.create_task_group() as tg:
        tg.start_soon(update, proc("A", call("B")))
        tg.start_soon(update, proc("B", call("A")))
    assert sorted(map(str, outcomes)) == ["ok", "procedure_call_cycle"]


async def test_rename_keeps_the_call():
    """CALL-SAVE-02：呼ばれる手順の名前を直しても切れず、get は今の名前で返す。"""
    service = make_service()
    await service.create(proc("B", WAIT))
    await service.create(proc("A", call("B")))
    await service.rename("B", "B2")
    assert (await service.get("A")).operations == (call("B2"),)
    got = await refused(service.delete("B2"))
    assert got.code == Code.PROCEDURE_IN_USE


async def test_delete_is_refused_while_called():
    """CALL-DEL-01、CALL-DEL-03、CALL-DEL-04、CALL-CAUSE-04"""
    service = make_service()
    await service.create(proc("B", WAIT))
    await service.create(proc("C", call("B")))
    await service.create(proc("A", call("B"), call("B")))
    got = await refused(service.delete("B"))
    assert got.code == Code.PROCEDURE_IN_USE
    assert (
        got.message
        == "手順 B は、ほかの手順から呼ばれている（呼んでいる手順：「A」、「C」）"
    )
    assert (await service.get("B")).operations == (WAIT,)
    await service.delete("A")
    await service.delete("C")
    await service.delete("B")
    assert (await refused(service.delete("B"))).code == Code.PROCEDURE_NOT_FOUND


async def test_delete_lists_at_most_twenty_callers():
    """CALL-DEL-02、CALL-RANGE-04"""
    service = make_service()
    await service.create(proc("B", WAIT))
    for number in range(25):
        await service.create(proc(f"C{number:02}", call("B")))
    got = await refused(service.delete("B"))
    assert got.message.endswith("「C19」 ほか 5 個）")
    assert "「C20」" not in got.message
