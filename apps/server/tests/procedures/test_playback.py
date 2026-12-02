"""再生中かどうか。図や表は docs/design/playback.md。"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import anyio
import pytest

from qata_server.app import Backend
from qata_server.errors import Code, QataError

from .fakes import (
    OPS,
    FakeAgent,
    FakeClock,
    GateClock,
    make_backend,
    procedure,
)

pytestmark = pytest.mark.anyio

WAIT: dict[str, Any] = {"operation": "wait", "arguments": {"milliseconds": 5000}}
RUNNING = "手順 p を再生している。再生が終わってから呼び直す"


async def refused(call: Callable[[], Any]) -> QataError:
    with pytest.raises(QataError) as info:
        await call()
    return info.value


async def start(tg: Any, backend: Backend, name: str = "p") -> None:
    tg.start_soon(backend.procedures.run, name)


async def running_backend(clock: GateClock, agent: FakeAgent | None = None):
    backend = make_backend(agent, clock=clock)
    await backend.procedures.create(procedure("p", [WAIT, OPS[1]]))
    return backend


async def test_idle_tools_call_agent_and_run_starts():
    """PLAY-STATE-01、PLAY-STATE-04、PLAY-STATE-02、PLAY-STATE-10：待機中は今のとおり。再生が終わると待機中。"""
    agent = FakeAgent()
    backend = make_backend(agent, clock=FakeClock())
    await backend.procedures.create(procedure("p", [WAIT]))
    assert await backend.get_screenshot() == b"png-1"
    await backend.press_key("KeyA")
    await backend.tap(1, 2)
    await backend.procedures.list()
    assert not backend.procedures.playback.is_running
    await backend.procedures.run("p")
    assert not backend.procedures.playback.is_running


async def test_running_refuses_tools_and_run_without_calling_agent():
    """PLAY-STATE-05、PLAY-STATE-07、PLAY-STATE-09、PLAY-CAUSE-01、PLAY-FORM-01、WAIT-RUN-02、PLAY-SEQ-01、PLAY-SEQ-02：再生中は断り、保存するツールは断らない。"""
    clock = GateClock()
    agent = FakeAgent()
    backend = await running_backend(clock, agent)
    await backend.procedures.create(procedure("q", [OPS[1]]))
    async with anyio.create_task_group() as tg:
        await start(tg, backend)
        await clock.waiting.wait()
        calls = [
            backend.get_screenshot,
            lambda: backend.press_key("KeyA"),
            lambda: backend.tap(0, 0),
            lambda: backend.procedures.run("p"),
            lambda: backend.procedures.run("q"),
            lambda: backend.procedures.run("none"),
        ]
        for call in calls:
            error = await refused(call)
            assert error.code == Code.PROCEDURE_RUNNING
            assert error.message == RUNNING
        assert agent.calls == []  # 断ったので、qata-agent は呼ばれていない
        # 保存するツールは断らない。再生は始めに読んだ中身で流す
        assert [s.name for s in await backend.procedures.list()] == ["p", "q"]
        await backend.procedures.delete("q")
        clock.release.set()
    assert agent.calls == [("key", "KeyA")]
    assert not backend.procedures.playback.is_running


async def test_name_is_the_one_at_start_even_if_renamed():
    """PLAY-FORM-02：途中で名前を直されても、始めたときの名前を言う。"""
    clock = GateClock()
    backend = await running_backend(clock)
    async with anyio.create_task_group() as tg:
        await start(tg, backend)
        await clock.waiting.wait()
        await backend.procedures.rename("p", "other")
        error = await refused(backend.get_screenshot)
        assert error.message == RUNNING
        clock.release.set()


async def test_invalid_name_is_not_shown():
    """PLAY-FORM-03、PLAY-STATE-11：決まりに合わない名前の再生は、名前を載せず、終われば解ける。"""
    backend = make_backend()
    bad = "a\nb"
    started = anyio.Event()
    release = anyio.Event()
    real_get = backend.procedures.read_graph

    async def slow_get():
        started.set()
        await release.wait()
        return await real_get()

    backend.procedures.read_graph = slow_get  # type: ignore[method-assign]
    async with anyio.create_task_group() as tg:

        async def run() -> None:
            with pytest.raises(QataError) as info:
                await backend.procedures.run(bad)
            assert info.value.code == Code.PROCEDURE_NOT_FOUND

        tg.start_soon(run)
        await started.wait()
        error = await refused(backend.get_screenshot)
        assert error.message == RUNNING.replace("p", "（名前の決まりに合わない名前）")
        release.set()
    assert not backend.procedures.playback.is_running


async def test_two_runs_at_once_only_one_plays():
    """PLAY-RACE-01

    同時の二つのうち、一つだけが再生し、もう一つは procedure_running。
    """
    clock = GateClock()
    backend = await running_backend(clock)
    results: list[object] = []

    async def run() -> None:
        try:
            results.append(await backend.procedures.run("p"))
        except QataError as exc:
            results.append(exc.code)

    async with anyio.create_task_group() as tg:
        tg.start_soon(run)
        tg.start_soon(run)
        await clock.waiting.wait()
        await anyio.sleep(0.05)
        assert results == [Code.PROCEDURE_RUNNING]
        clock.release.set()
    assert len(results) == 2
    assert clock.slept == [5.0]


class SlowTool(FakeAgent):
    async def get_screenshot(self) -> bytes:
        self.entered.set()
        await self.release.wait()
        return await super().get_screenshot()

    entered: anyio.Event
    release: anyio.Event


async def test_run_while_single_tools_run_is_not_refused():
    """PLAY-RACE-02、PLAY-RACE-03

    一つずつのツールが動いている間の run_procedure は始まり、ツール同士も断らない。
    """
    agent = SlowTool()
    agent.entered, agent.release = anyio.Event(), anyio.Event()
    backend = make_backend(agent, clock=FakeClock())
    await backend.procedures.create(procedure("p", [WAIT]))
    async with anyio.create_task_group() as tg:
        tg.start_soon(backend.get_screenshot)
        await agent.entered.wait()
        await backend.press_key("KeyA")  # ツール同士は断らない
        assert (await backend.procedures.run("p")).operation_count == 1
        agent.release.set()
    assert ("key", "KeyA") in agent.calls


async def test_argument_errors_do_not_start_playback():
    """PLAY-STATE-03：引数の誤りで終わった run_procedure は、再生中を作らない。"""
    backend = make_backend()
    # 引数の確かめは、ツールのファイルが先にする（tests/mcp/test_busy.py）。ここでは、
    # 再生が一度終われば解けていること、断られても再生中を作らないことを見る
    with pytest.raises(QataError):
        await backend.procedures.run("none")
    assert not backend.procedures.playback.is_running
    clock = GateClock()
    busy = await running_backend(clock)
    async with anyio.create_task_group() as tg:
        await start(tg, busy)
        await clock.waiting.wait()
        await refused(lambda: busy.procedures.run("p"))
        assert busy.procedures.playback.is_running  # 断られても、元の再生は続く
        clock.release.set()
    assert not busy.procedures.playback.is_running


async def test_released_after_every_way_to_end():
    """PLAY-STATE-11、PLAY-STATE-12、PLAY-CAUSE-04：止まった・予期しないエラーで終わっても、次のツールは断られない。"""
    error = QataError(Code.INPUT_FAILED, "ロック中")
    for agent in (FakeAgent(fail_at=1, error=error), FakeAgent(1, RuntimeError("x"))):
        backend = make_backend(agent, clock=FakeClock())
        await backend.procedures.create(procedure("p", [OPS[1]]))
        with pytest.raises(QataError) as info:
            await backend.procedures.run("p")
        assert info.value.code == Code.PROCEDURE_STEP_FAILED
        assert not backend.procedures.playback.is_running
        await backend.get_screenshot()


async def test_cancel_while_waiting_stops_and_releases():
    """PLAY-STOP-01、PLAY-STOP-04、PLAY-STATE-13、WAIT-RUN-06

    wait の途中の取り消しは、待つのをやめ、次に進まず、解く。
    """
    clock = GateClock()
    agent = FakeAgent()
    backend = await running_backend(clock, agent)
    with anyio.CancelScope() as scope:
        async with anyio.create_task_group() as tg:
            await start(tg, backend)
            await clock.waiting.wait()
            scope.cancel()
    assert agent.calls == []  # 次の操作（press_key）に進んでいない
    assert not backend.procedures.playback.is_running
    await backend.get_screenshot()


class GatedAgent(FakeAgent):
    def __init__(self) -> None:
        super().__init__()
        self.entered = anyio.Event()
        self.release = anyio.Event()
        self.finished = False

    async def press_key(self, key: str) -> None:
        self.entered.set()
        await self.release.wait()
        self.finished = True
        await super().press_key(key)


async def test_cancel_during_agent_call_waits_for_it_then_stops():
    """PLAY-STOP-02、PLAY-STOP-03

    qata-agent を呼ぶ途中の取り消しは、呼び出しの終わりを待ってから止め、次に進まない。
    """
    agent = GatedAgent()
    backend = make_backend(agent, clock=FakeClock())
    await backend.procedures.create(procedure("p", [OPS[1], OPS[2]]))
    scopes: list[anyio.CancelScope] = []

    async def play() -> None:
        with anyio.CancelScope() as scope:
            scopes.append(scope)
            await backend.procedures.run("p")

    async with anyio.create_task_group() as tg:
        tg.start_soon(play)
        await agent.entered.wait()
        scopes[0].cancel()
        await anyio.sleep(0.05)
        assert backend.procedures.playback.is_running  # まだ呼び出しの途中
        agent.release.set()
    assert agent.finished
    assert agent.calls == [("key", "KeyA")]  # 次の take_screenshot には進まない
    assert not backend.procedures.playback.is_running


async def test_cancel_after_last_operation_returns_nothing():
    """PLAY-STOP-03：最後の操作が終わったときの取り消しも、止まる（結果は返さない）。"""
    agent = GatedAgent()
    backend = make_backend(agent, clock=FakeClock())
    await backend.procedures.create(procedure("p", [OPS[1]]))
    outcome: list[object] = []

    async def run() -> None:
        outcome.append(await backend.procedures.run("p"))

    with anyio.CancelScope() as scope:
        async with anyio.create_task_group() as tg:
            tg.start_soon(run)
            await agent.entered.wait()
            scope.cancel()
            agent.release.set()
    assert outcome == []
    assert not backend.procedures.playback.is_running


async def test_logs(log_lines: Callable[[], list[str]]):
    """LOG-EVENT-19、LOG-EVENT-20、LOG-EVENT-21、PLAY-STOP-04：断ったこと・待ったこと・取り消しで止めたことが出る。"""
    clock = GateClock()
    backend = await running_backend(clock)
    with anyio.CancelScope() as scope:
        async with anyio.create_task_group() as tg:
            await start(tg, backend)
            await clock.waiting.wait()
            await refused(backend.get_screenshot)
            scope.cancel()
    text = "\n".join(log_lines())
    assert "再生中なので断った procedure=p code=procedure_running" in text
    assert "待つ（5000 ミリ秒） operation=wait procedure=p step=1" in text
    assert "取り消しにより再生を止めた（0 番目の操作の後） procedure=p" in text
    # 取り消しでは、再生が終わったログを出さない
    assert "手順の再生が終わった" not in text


async def test_cancel_while_reading_does_not_start_first_operation(
    log_lines: Callable[[], list[str]],
):
    """PLAY-STOP-09、PLAY-STOP-04

    手順を読む間に取り消されたら、一つ目の操作の前で止まり、qata-agent を呼ばない。
    """
    agent = FakeAgent()
    backend = make_backend(agent, clock=FakeClock())
    await backend.procedures.create(procedure("p", [OPS[1]]))
    reading, release = anyio.Event(), anyio.Event()
    real_get = backend.procedures.read_graph

    async def slow_get():
        found = await real_get()
        reading.set()
        with anyio.CancelScope(shield=True):  # 読みは取り消しから守られたまま戻る
            await release.wait()
        return found

    backend.procedures.read_graph = slow_get  # type: ignore[method-assign]
    scopes: list[anyio.CancelScope] = []

    async def play() -> None:
        with anyio.CancelScope() as scope:
            scopes.append(scope)
            await backend.procedures.run("p")

    async with anyio.create_task_group() as tg:
        tg.start_soon(play)
        await reading.wait()
        scopes[0].cancel()
        release.set()
    assert agent.calls == []
    assert not backend.procedures.playback.is_running
    assert "取り消しにより再生を止めた（0 番目の操作の後）" in "\n".join(log_lines())


class FailingAfterCancel(GatedAgent):
    async def press_key(self, key: str) -> None:
        self.entered.set()
        await self.release.wait()
        raise QataError(Code.AGENT_UNREACHABLE, "つながらない")


async def test_failure_after_cancel_is_logged_as_cancel(
    log_lines: Callable[[], list[str]],
):
    """PLAY-STOP-12

    取り消されたあとに、守られた呼び出しが失敗しても、取り消しとして止める。
    """
    agent = FailingAfterCancel()
    backend = make_backend(agent, clock=FakeClock())
    await backend.procedures.create(procedure("p", [OPS[1]]))
    scopes: list[anyio.CancelScope] = []

    async def play() -> None:
        with anyio.CancelScope() as scope:
            scopes.append(scope)
            await backend.procedures.run("p")

    async with anyio.create_task_group() as tg:
        tg.start_soon(play)
        await agent.entered.wait()
        scopes[0].cancel()
        agent.release.set()
    text = "\n".join(log_lines())
    assert "取り消しにより再生を止めた（0 番目の操作の後）" in text
    assert "手順の再生が途中で止まった" not in text
