"""手順の中の wait の再生。図や表は docs/design/wait.md と procedure-run.md。"""

from __future__ import annotations

from typing import Any

import pytest

from qata_server.errors import Code, QataError
from qata_server.procedures.model import Procedure

from .fakes import OPS, FakeAgent, FakeClock, make_service, procedure

pytestmark = pytest.mark.anyio

WAIT_1500: dict[str, Any] = {"operation": "wait", "arguments": {"milliseconds": 1500}}


class SeeingClock(FakeClock):
    """眠るときに、そこまでに qata-agent が呼ばれた回数を覚える時計。"""

    def __init__(self, agent: FakeAgent) -> None:
        super().__init__()
        self.agent = agent
        self.calls_before: list[int] = []

    async def sleep(self, seconds: float) -> None:
        self.calls_before.append(len(self.agent.calls))
        await super().sleep(seconds)


async def test_wait_sleeps_between_operations_without_calling_agent():
    """WAIT-RUN-01、RUN-STEP-04、WAIT-RUN-04

    待って次に進む。qata-agent は呼ばず、画像も足さない。
    """
    agent = FakeAgent()
    clock = SeeingClock(agent)
    service = make_service(agent, clock=clock)
    await service.create(procedure("p", [OPS[0], WAIT_1500, OPS[2]]))
    result = await service.run("p")
    assert agent.calls == [("tap", 200, 300), ("screenshot",)]
    assert clock.calls_before == [1]  # 一つ目の操作のあと、二つ目の前に待った
    assert clock.time >= 1.5
    assert result.operation_count == 3
    assert result.images == (b"png-1",)


async def test_unexpected_error_while_waiting_stops_the_step():
    """WAIT-RUN-03、WAIT-CAUSE-03

    wait の中の予期しない例外は、internal_error で止まる。
    """
    service = make_service(clock=FakeClock(error=RuntimeError("secret")))
    await service.create(procedure("p", [WAIT_1500, OPS[1]]))
    with pytest.raises(QataError) as info:
        await service.run("p")
    assert info.value.code == Code.PROCEDURE_STEP_FAILED
    assert info.value.message == (
        "手順 p の 1 番目の操作（wait）で止まった：internal_error"
    )


async def test_no_limit_on_total_waiting():
    """WAIT-RUN-05、WAIT-RANGE-03：60 秒の wait を 100 個続けても、最後まで流す。"""
    clock = FakeClock()
    service = make_service(clock=clock)
    long = {"operation": "wait", "arguments": {"milliseconds": 60000}}
    await service.create(procedure("p", [long] * 100))
    assert (await service.run("p")).operation_count == 100
    assert clock.time >= 6000


@pytest.mark.parametrize("value", [0, 60001, "1000"])
async def test_check_before_start_rejects_bad_wait(value: Any):
    """WAIT-SAVE-03、WAIT-CAUSE-02：保存先の中身が決まりから外れていたら、一つも実行しない。"""
    agent = FakeAgent()
    clock = FakeClock()
    service = make_service(agent, clock=clock)
    bad = {"operation": "wait", "arguments": {"milliseconds": value}}
    stored = Procedure("p", None, (OPS[0], bad))
    assert service._store.insert(stored)  # pyright: ignore[reportPrivateUsage]
    with pytest.raises(QataError) as info:
        await service.run("p")
    assert info.value.code == Code.PROCEDURE_STEP_FAILED
    first = info.value.message.splitlines()[0]
    assert first == "手順 p の 2 番目の操作（wait）で止まった：invalid_arguments"
    assert agent.calls == []
    assert clock.slept == []
