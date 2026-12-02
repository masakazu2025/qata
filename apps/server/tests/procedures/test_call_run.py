"""手順の中の呼び出しの再生。図や表は docs/design/procedure-call.md。"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import anyio
import pytest
from sqlalchemy import Engine, text

from qata_server.errors import Code, QataError
from qata_server.procedures.model import Procedure
from qata_server.procedures.stored_calls import Snapshot

from .fakes import (
    OPS,
    FakeAgent,
    FakeClock,
    GateClock,
    make_backend,
    make_service,
    make_store,
)
from .test_calls import WAIT, call, proc, refused

pytestmark = pytest.mark.anyio

KEY = OPS[1]
TAP = OPS[0]
SHOT = OPS[2]
ARROW = " → "


async def stopped(service: Any, name: str = "A") -> QataError:
    got = await refused(service.run(name))
    assert got.code == Code.PROCEDURE_STEP_FAILED
    return got


async def test_called_operations_run_between_the_callers_operations():
    """CALL-RUN-01、CALL-SEQ-01：呼ばれる手順の操作が、呼ぶ側の間に順に実行される。"""
    agent = FakeAgent()
    service = make_service(agent)
    await service.create(proc("C", TAP, SHOT))
    await service.create(proc("B", KEY, call("C")))
    await service.create(proc("A", SHOT, call("B"), KEY))
    result = await service.run("A")
    assert [c[0] for c in agent.calls] == [
        "screenshot",
        "key",
        "tap",
        "screenshot",
        "key",
    ]
    # CALL-RUN-02：呼ばれる手順の中の画像も、撮った順に入る
    assert result.images == (b"png-1", b"png-2")
    # CALL-RUN-07：名前と個数は、指した手順のもの
    assert (result.name, result.operation_count) == ("A", 3)


async def test_failure_in_called_procedure_returns_the_path():
    """CALL-RUN-03、CALL-PATH-01、CALL-CAUSE-06、CALL-SEQ-02"""
    error = QataError(Code.AGENT_UNREACHABLE, "つながらない")
    agent = FakeAgent(fail_at=3, error=error)
    service = make_service(agent)
    await service.create(proc("B", TAP, KEY))
    await service.create(proc("A", KEY, call("B"), KEY))
    got = await stopped(service)
    first, second = got.message.splitlines()
    assert first == (
        "手順 A の 2 番目の操作（call_procedure）"
        + ARROW
        + "手順 B の 2 番目の操作（press_key）で止まった：agent_unreachable"
    )
    assert second == "つながらない"
    assert len(agent.calls) == 3  # 呼ぶ側の残りの操作は実行しない


async def test_failure_without_call_keeps_the_single_step_form():
    """CALL-PATH-02"""
    agent = FakeAgent(fail_at=1, error=QataError(Code.INPUT_FAILED))
    service = make_service(agent)
    await service.create(proc("A", KEY))
    got = await stopped(service)
    assert got.message == "手順 A の 1 番目の操作（press_key）で止まった：input_failed"


async def test_check_before_start_reaches_called_operations():
    """CALL-RUN-05、CALL-PATH-03：呼ばれる手順の受け付けない操作は、一つも実行せずに道筋で返す。"""
    agent = FakeAgent()
    service = make_service(agent)
    bad = {"operation": "press_key", "arguments": {"key": "Nope"}}
    await service.create(proc("B", KEY))
    await service.create(proc("A", KEY, call("B")))
    service._store.replace(  # pyright: ignore[reportPrivateUsage]  # テストだけが中を見る
        proc("B", KEY, bad)
    )
    got = await stopped(service)
    first = got.message.splitlines()[0]
    assert first == (
        "手順 A の 2 番目の操作（call_procedure）"
        + ARROW
        + "手順 B の 2 番目の操作（press_key）で止まった：invalid_arguments"
    )
    assert agent.calls == []


def graph_of(*procedures: Procedure) -> Callable[[], Any]:
    def read() -> Snapshot:
        return Snapshot({one.name: one for one in procedures})

    return read


@pytest.mark.parametrize(
    ("graph", "code", "last"),
    [
        pytest.param(
            [proc("A", KEY, call("X"))],
            Code.PROCEDURE_NOT_FOUND,
            "手順 A の 2 番目の操作（call_procedure）で止まった：procedure_not_found",
            id="CALL-RUN-05-not-found",
        ),
        pytest.param(
            [proc("A", call("B")), proc("B", KEY, call("A"))],
            Code.PROCEDURE_CALL_CYCLE,
            "手順 B の 2 番目の操作（call_procedure）で止まった：procedure_call_cycle",
            id="CALL-RUN-05-cycle",
        ),
        pytest.param(
            [proc(f"P{n}", call(f"P{n + 1}")) for n in range(1, 6)] + [proc("P6", KEY)],
            Code.PROCEDURE_TOO_LARGE,
            "手順 P5 の 1 番目の操作（call_procedure）で止まった：procedure_too_large",
            id="CALL-RUN-05-depth",
        ),
        pytest.param(
            [proc("A", *[call("Q")] * 11), proc("Q", *[KEY] * 100)],
            Code.PROCEDURE_TOO_LARGE,
            "手順 A の 11 番目の操作（call_procedure）で止まった：procedure_too_large",
            id="CALL-RUN-06",
        ),
    ],
)
async def test_check_before_start_finds_call_problems(
    graph: list[Procedure], code: Code, last: str
):
    """CALL-RUN-05、CALL-RUN-06、CALL-PATH-03、CALL-CAUSE-05：実行しない。"""
    agent = FakeAgent()
    service = make_service(agent)
    service.read_graph_now = graph_of(*graph)  # type: ignore[method-assign]
    got = await stopped(service, graph[0].name)
    first = got.message.splitlines()[0]
    assert first.endswith(last)
    assert first.endswith(f"：{code}")
    assert agent.calls == []


class EditingAgent(FakeAgent):
    """最初の操作の途中で、呼ばれる手順を直し、名前を直す偽物。"""

    def __init__(self) -> None:
        super().__init__()
        self.service: Any = None

    async def tap(self, x: int, y: int) -> None:
        await super().tap(x, y)
        await self.service.update(proc("B", SHOT))
        await self.service.rename("B", "B2")


async def test_run_uses_what_was_read_at_the_start():
    """CALL-RUN-04、CALL-BUSY-03：途中で直されても名前を直されても、始めに読んだ中身と名前で流す。"""
    agent = EditingAgent()
    service = make_service(agent)
    agent.service = service
    await service.create(proc("B", KEY, KEY))
    await service.create(proc("A", TAP, call("B")))
    await service.run("A")
    assert [c[0] for c in agent.calls] == ["tap", "key", "key"]


async def test_dangling_call_is_internal_error():
    """CALL-RUN-08、CALL-CAUSE-07：保存した呼び出しの先が読めなければ、操作は始まらず、例外のまま。"""
    store = make_store()
    engine: Engine = store._engine  # pyright: ignore[reportPrivateUsage]  # テストだけが中を見る
    body = '[{"operation": "call_procedure", "arguments": {"procedure_id": "zzz"}}]'
    with engine.begin() as connection:
        connection.execute(
            text(
                "insert into procedures (id, name, description, operations)"
                " values ('id1', 'A', null, :body)"
            ),
            {"body": body},
        )
    agent = FakeAgent()
    service = make_service(agent, store=store)
    with pytest.raises(ValueError, match="読めない"):
        await service.run("A")
    assert agent.calls == []


async def running(clock: GateClock, agent: FakeAgent | None = None):
    """A は press_key → B を呼ぶ → take_screenshot。B は wait（長い）→ tap_screen。"""
    backend = make_backend(agent or FakeAgent(), clock=clock)
    await backend.procedures.create(proc("B", WAIT_LONG, TAP))
    await backend.procedures.create(proc("A", KEY, call("B"), SHOT))
    return backend


WAIT_LONG: dict[str, Any] = {"operation": "wait", "arguments": {"milliseconds": 5000}}


async def test_playback_rules_hold_while_a_called_procedure_runs(
    log_lines: Callable[[], list[str]],
):
    """CALL-BUSY-01、CALL-BUSY-02、CALL-BUSY-03、CALL-PATH-04、CALL-LOG-01"""
    clock = GateClock()
    agent = FakeAgent()
    backend = await running(clock, agent)
    with anyio.CancelScope() as scope:
        async with anyio.create_task_group() as tg:
            tg.start_soon(backend.procedures.run, "A")
            await clock.waiting.wait()
            # 呼ばれる手順の wait の途中も再生中で、名前は指した手順のもの
            got = await refused(backend.get_screenshot())
            assert got.code == Code.PROCEDURE_RUNNING
            assert "手順 A を再生している" in got.message
            await backend.procedures.update(proc("B", KEY))  # 直すのは断らない
            scope.cancel()
    assert not backend.procedures.playback.is_running
    # 取り消した後は、呼ばれる手順の次の操作にも、呼ぶ側の次の操作にも進まない
    assert agent.calls == [("key", "KeyA")]
    text_ = "\n".join(log_lines())
    assert (
        "取り消しにより再生を止めた（手順 A の 1 番目の操作（press_key）の後）" in text_
    )
    assert (
        "呼ばれる手順に入った（手順 A の 2 番目の操作（call_procedure）） procedure=B"
        in text_
    )


async def test_delete_is_refused_while_the_caller_runs():
    """CALL-BUSY-03：再生中でも、呼ばれている手順は消せない。"""
    clock = GateClock()
    backend = await running(clock)
    with anyio.CancelScope() as scope:
        async with anyio.create_task_group() as tg:
            tg.start_soon(backend.procedures.run, "A")
            await clock.waiting.wait()
            got = await refused(backend.procedures.delete("B"))
            assert got.code == Code.PROCEDURE_IN_USE
            scope.cancel()


async def test_enter_and_exit_are_logged(log_lines: Callable[[], list[str]]):
    """CALL-LOG-01、LOG-EVENT-22"""
    service = make_service()
    await service.create(proc("B", KEY))
    await service.create(proc("A", call("B"), KEY))
    await service.run("A")
    lines = log_lines()
    enter = "呼ばれる手順に入った（手順 A の 1 番目の操作（call_procedure））"
    leave = enter.replace("手順に入った", "手順から出た")
    at = {
        text_: index
        for index, line in enumerate(lines)
        for text_ in (enter, leave)
        if text_ in line
    }
    assert at[enter] < at[leave]
    assert any(
        "procedure=A step=2" in line and "操作を実行する" in line for line in lines
    )


async def test_refusal_is_logged(log_lines: Callable[[], list[str]]):
    """CALL-LOG-02、CALL-SEQ-03"""
    service = make_service()
    await refused(service.create(proc("A", call("x"))))
    text_ = "\n".join(log_lines())
    assert "保存の確かめで断った procedure=A code=procedure_not_found" in text_


async def test_wait_clock_is_used_in_called_procedure():
    """CALL-RUN-01：呼ばれる手順の wait も、決めた時間だけ待つ。"""
    clock = FakeClock()
    service = make_service(clock=clock)
    await service.create(proc("B", WAIT_LONG))
    await service.create(proc("A", call("B")))
    await service.run("A")
    assert clock.slept == [5.0]


def corrupt(store: Any, name: str, body: str = '"x"') -> None:
    """保存先の中身を手で壊す（既定は、操作の並びが並びでない。body を文で渡せる）。"""
    engine: Engine = store._engine  # pyright: ignore[reportPrivateUsage]  # テストだけが中を見る
    with engine.begin() as connection:
        connection.execute(
            text("update procedures set operations = :body where name = :name"),
            {"name": name, "body": body},
        )


async def test_one_unreadable_procedure_does_not_stop_the_others():
    """CALL-CAUSE-08、CALL-RUN-08：読めない手順があっても、関係のない手順はそのまま使える。"""
    agent = FakeAgent()
    store = make_store()
    service = make_service(agent, store=store)
    await service.create(proc("X", KEY))
    await service.create(proc("Y", WAIT))
    await service.create(proc("U", KEY))
    await service.create(proc("A", call("U")))
    corrupt(store, "U")
    await service.create(proc("Z", KEY))
    await service.update(proc("X", KEY, KEY))
    assert (await service.run("X")).operation_count == 2
    await service.rename("Y", "Y2")
    # 読めない手順に触れるものは internal_error（例外のまま）
    with pytest.raises(ValueError, match="読めない"):
        await service.run("U")
    with pytest.raises(ValueError, match="読めない"):
        await service.run("A")
    with pytest.raises(ValueError, match="読めない"):
        await service.create(proc("C", call("U")))
    assert (await refused(service.create(proc("U", KEY)))).code == (
        Code.PROCEDURE_ALREADY_EXISTS
    )
    # 読めない手順は、ツールから消して直せる（呼ばれていても）
    await service.delete("U")
    with pytest.raises(ValueError, match="読めない"):  # A の呼び出しの先は、もうない
        await service.run("A")


async def test_one_thousand_operations_run_and_the_next_one_stops():
    """CALL-RUN-06、CALL-RANGE-02：1000 個は流れ、1001 個目で止まる。"""
    agent = FakeAgent()
    service = make_service(agent)
    query = proc("Q", *[KEY] * 100)
    service.read_graph_now = graph_of(  # type: ignore[method-assign]
        proc("A", *[call("Q")] * 10), query
    )
    await service.run("A")
    assert len(agent.calls) == 1000
    agent = FakeAgent()
    service = make_service(agent)
    service.read_graph_now = graph_of(  # type: ignore[method-assign]
        proc("A", *[call("Q")] * 10, KEY), query
    )
    got = await stopped(service)
    assert got.message.splitlines()[0] == (
        "手順 A の 11 番目の操作（press_key）で止まった：procedure_too_large"
    )
    assert agent.calls == []


@pytest.mark.parametrize("body", ["not json", "[1]", "null", '"x"', "{}"])
async def test_unreadable_bodies_are_set_apart(
    body: str, log_lines: Callable[[], list[str]]
):
    """CALL-CAUSE-08、CALL-CAUSE-07、CALL-LOG-03：読めない中身は、その手順だけ。"""
    store = make_store()
    service = make_service(FakeAgent(), store=store)
    await service.create(proc("X", KEY))
    await service.create(proc("U", KEY))
    corrupt(store, "U", body)
    await service.create(proc("Z", KEY))
    assert (await service.run("X")).operation_count == 1
    assert "保存先に読めない手順がある procedure=U" in "\n".join(log_lines())
    with pytest.raises(ValueError, match="読めない"):
        await service.run("U")
    await service.delete("U")
    await service.create(proc("U", KEY))  # 消した名前は、また使える


async def test_unreadable_procedure_can_be_replaced_by_update():
    """CALL-CAUSE-08：読めない手順は update で置き換えられる。"""
    store = make_store()
    service = make_service(FakeAgent(), store=store)
    await service.create(proc("U", KEY))
    corrupt(store, "U", "not json")
    got = await refused(service.update(proc("U", call("U"))))
    assert got.code == Code.PROCEDURE_CALL_CYCLE
    await service.update(proc("U", KEY, KEY))
    assert (await service.run("U")).operation_count == 2
