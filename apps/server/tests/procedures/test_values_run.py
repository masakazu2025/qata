"""渡す値を使う再生。図や表は docs/design/procedure-values.md の VAL-RUN・VAL-HIDE。"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import anyio
import httpx
import pytest

from qata_server.agent import AgentClient
from qata_server.errors import Code, QataError

from ..conftest import fake_agent
from .fakes import FakeAgent, FakeClock, GateClock, make_backend, make_service
from .test_calls import refused
from .values_fakes import call, declared, param, press, ref, tap, wait

pytestmark = pytest.mark.anyio

KP = param("k", "string")
INNER = declared(
    "inner",
    [tap(ref("x"), ref("y")), press(ref("k")), wait(ref("ms"))],
    KP,
    param("x"),
    param("y"),
    param("ms"),
)
FORWARD = {name: ref(name) for name in ("k", "x", "y", "ms")}
GIVEN: dict[str, Any] = {"k": "KeyA", "x": 4321, "y": 8765, "ms": 1234}
VALUE_TEXTS = ("KeyA", "4321", "8765", "1234")


async def prepared(agent: Any = None, clock: Any = None) -> Any:
    service = make_service(agent, clock=clock or FakeClock())
    params = list(INNER.parameters)
    declared_params = [one.as_dict() for one in params]
    await service.create(INNER)
    await service.create(declared("mid", [call("inner", FORWARD)], *declared_params))
    await service.create(declared("outer", [call("mid", FORWARD)], *declared_params))
    return service


@pytest.mark.parametrize("name", ["inner", "mid", "outer"])
async def test_values_reach_the_agent_through_calls(name: str):
    """VAL-RUN-05、VAL-RUN-08、VAL-RUN-09、VAL-RUN-12、VAL-SEQ-01

    一段・二段・三段の呼び出しで、外で渡した値が一番内側の操作に届く。
    """
    agent, clock = FakeAgent(), FakeClock()
    service = await prepared(agent, clock)
    result = await service.run(name, GIVEN)
    assert agent.calls == [("tap", 4321, 8765), ("key", "KeyA")]
    assert clock.slept == [1.234]
    assert result.name == name


async def test_each_call_has_its_own_values():
    """VAL-RUN-10：同じ手順を二回呼べば、呼び出しごとの値で置き換える。"""
    clock = FakeClock()
    service = make_service(clock=clock)
    await service.create(declared("W", [wait(ref("ms"))], param("ms")))
    await service.create(
        declared("C", [call("W", {"ms": 1000}), call("W", {"ms": 2000})])
    )
    await service.run("C")
    assert clock.slept == [1.0, 2.0]


async def test_caller_parameters_are_not_visible_without_values():
    """VAL-RUN-09：呼ぶ側のパラメータは、values で渡さない限り届かない。"""
    agent = FakeAgent()
    service = make_service(agent)
    await service.create(declared("K", [press(ref("k"))], KP))
    await service.create(declared("C", [call("K", {"k": "KeyB"})], KP))
    await service.run("C", {"k": "KeyA"})
    assert agent.calls == [("key", "KeyB")]


@pytest.mark.parametrize(
    ("values", "detail"),
    [
        pytest.param(None, "足りない：ms", id="missing"),
        pytest.param({"ms": "1000"}, "種類が違う：ms", id="type"),
        pytest.param({"ms": 1000, "other": 1}, "余る：other", id="extra"),
    ],
)
async def test_mismatched_run_is_refused_without_playing(
    values: Any, detail: str, log_lines: Callable[[], list[str]]
):
    """VAL-RUN-04、VAL-CAUSE-04、VAL-SEQ-02、LOG-EVENT-23"""
    agent = FakeAgent()
    service = make_service(agent)
    await service.create(declared("W", [press("KeyA"), wait(ref("ms"))], param("ms")))
    began: list[str] = []
    real_begin = service.playback.begin

    def begin(name: str) -> Any:
        began.append(name)
        return real_begin(name)

    service.playback.begin = begin  # type: ignore[method-assign]
    got = await refused(service.run("W", values))
    assert got.code == Code.PROCEDURE_VALUES_MISMATCH
    assert got.message == f"手順 W の parameters と values が合わない（{detail}）"
    assert began == []  # 再生中を作らない
    assert agent.calls == []
    line = f"値が合わないので再生を断った（{detail}） procedure=W"
    assert f"{line} code=procedure_values_mismatch" in "\n".join(log_lines())


async def test_order_running_then_existence_then_values():
    """VAL-RUN-02、VAL-RUN-03：再生中か → 手順があるか → 値が合うか。"""
    clock = GateClock()
    backend = make_backend(clock=clock)
    service = backend.procedures
    await service.create(declared("W", [wait(ref("ms"))], param("ms")))
    got = await refused(service.run("none", {"a": 1}))
    assert got.code == Code.PROCEDURE_NOT_FOUND
    assert not service.playback.is_running
    async with anyio.create_task_group() as tg:
        tg.start_soon(service.run, "W", {"ms": 20000})
        await clock.waiting.wait()
        for name in ("W", "none"):
            got = await refused(service.run(name, {"ms": "x"}))
            assert got.code == Code.PROCEDURE_RUNNING
        clock.release.set()


@pytest.mark.parametrize(
    ("values", "step", "field", "message"),
    [
        pytest.param(
            {"k": "NoSuchKey"},
            "2 番目の操作（press_key）",
            "key（パラメータ k）",
            "受け付けるキーの名前でない",
            id="key",
        ),
        pytest.param(
            {"x": -98765},
            "1 番目の操作（tap_screen）",
            "x（パラメータ x）",
            "x は、0 以上",
            id="tap",
        ),
        pytest.param(
            {"ms": -7777},
            "3 番目の操作（wait）",
            "milliseconds（パラメータ ms）",
            "1〜60000",
            id="wait-low",
        ),
        pytest.param(
            {"ms": 98765},
            "3 番目の操作（wait）",
            "milliseconds（パラメータ ms）",
            "1〜60000",
            id="wait-high",
        ),
    ],
)
async def test_bad_substituted_value_stops_before_start(
    values: dict[str, Any],
    step: str,
    field: str,
    message: str,
    log_lines: Callable[[], list[str]],
):
    """VAL-RUN-07、VAL-CAUSE-06、VAL-HIDE-01、VAL-SEQ-03

    一つも実行せずに道筋で返し、説明とログに渡した値を出さない。
    """
    agent = FakeAgent()
    service = await prepared(agent)
    got = await refused(service.run("mid", {**GIVEN, **values}))
    assert got.code == Code.PROCEDURE_STEP_FAILED
    first, second, third = got.message.splitlines()
    assert first == (
        "手順 mid の 1 番目の操作（call_procedure） → "
        f"手順 inner の {step}で止まった：invalid_arguments"
    )
    assert message in second
    assert third.startswith("パラメータの値を使った欄：")
    assert field in third
    assert agent.calls == []
    logged = "\n".join(log_lines())
    for value in values.values():
        assert str(value) not in got.message
        assert str(value) not in logged
    assert not service.playback.is_running


async def test_changed_callee_is_found_before_start():
    """VAL-RUN-06、VAL-CAUSE-05：呼ばれる手順が後で直されたら、一つも実行せずに道筋で返す。"""
    agent = FakeAgent()
    service = make_service(agent)
    await service.create(declared("W", [wait(ref("ms"))], param("ms")))
    await service.create(declared("C", [press("KeyA"), call("W", {"ms": 1})]))
    await service.update(declared("W", [wait(ref("delay"))], param("delay")))
    got = await refused(service.run("C"))
    assert got.code == Code.PROCEDURE_STEP_FAILED
    assert got.message.splitlines() == [
        "手順 C の 2 番目の操作（call_procedure）で止まった：procedure_values_mismatch",
        "手順 W の parameters と values が合わない（足りない：delay、余る：ms）",
    ]
    assert agent.calls == []


async def test_run_uses_values_decided_at_the_start():
    """VAL-RUN-11：途中で値の入れ物や手順が直されても、始めのもので流す。"""
    clock, agent = GateClock(), FakeAgent()
    service = make_service(agent, clock=clock)
    await service.create(declared("K", [wait(1), press(ref("k"))], KP))
    values = {"k": "KeyA"}
    async with anyio.create_task_group() as tg:
        tg.start_soon(service.run, "K", values)
        await clock.waiting.wait()
        values["k"] = "KeyB"
        await service.update(declared("K", [press("KeyC")]))
        clock.release.set()
    assert agent.calls == [("key", "KeyA")]


async def test_values_do_not_appear_in_logs(log_lines: Callable[[], list[str]]):
    """VAL-HIDE-02、VAL-HIDE-03、LOG-EVENT-20：待つ時間・キー・位置を出さない。"""
    sent: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(request.content.decode())
        return httpx.Response(200, content=request.content, headers=JSON)

    agent = AgentClient(transport=fake_agent(handler))
    service = await prepared(agent)
    await service.run("outer", GIVEN)
    assert len(sent) == 2
    logged = "\n".join(log_lines())
    assert "待つ（（渡した値） ミリ秒）" in logged
    assert "qata-agent にキーを押させる：（渡した値）" in logged
    assert "qata-agent にタップさせる：(（渡した値）, （渡した値）)" in logged
    for value in VALUE_TEXTS:
        assert value not in logged


JSON = {"content-type": "application/json"}


@pytest.mark.parametrize(
    ("operation", "reply", "secret"),
    [
        pytest.param(press(ref("k")), b'{"key": "KeyB"}', "KeyA", id="key"),
        pytest.param(tap(ref("x"), 2), b'{"x": 1, "y": 1}', "4321", id="tap"),
    ],
)
async def test_agent_mismatch_hides_the_sent_value(
    operation: dict[str, Any],
    reply: bytes,
    secret: str,
    log_lines: Callable[[], list[str]],
):
    """VAL-HIDE-04：qata-agent が違う値を返しても、送った値を出さない。"""
    transport = fake_agent(
        lambda request: httpx.Response(200, content=reply, headers=JSON)
    )
    service = make_service(AgentClient(transport=transport))
    await service.create(declared("p", [operation], KP, param("x")))
    got = await refused(service.run("p", {"k": "KeyA", "x": 4321}))
    assert "agent_error" in got.message
    assert "（渡した値）" in got.message
    assert secret not in got.message
    assert secret not in "\n".join(log_lines())


async def test_literal_operation_still_logs_its_value(
    log_lines: Callable[[], list[str]],
):
    """VAL-HIDE-03：参照のない操作は、今のとおり値を出す（隠すのは次の操作に残らない）。"""
    transport = fake_agent(
        lambda request: httpx.Response(200, content=request.content, headers=JSON)
    )
    service = make_service(AgentClient(transport=transport))
    await service.create(declared("p", [press(ref("k")), press("KeyZ")], KP))
    await service.run("p", {"k": "KeyA"})
    logged = "\n".join(log_lines())
    assert "キーを押させる：KeyZ" in logged
    assert "KeyA" not in logged


async def test_unexpected_error_does_not_log_the_value(
    log_lines: Callable[[], list[str]],
):
    """VAL-HIDE-05：例外の文に値が入りうるので、型の名前だけを出す。"""
    agent = FakeAgent(fail_at=1, error=RuntimeError("got KeyA"))
    service = make_service(agent)
    await service.create(declared("p", [press(ref("k"))], KP))
    got = await refused(service.run("p", {"k": "KeyA"}))
    assert "internal_error" in got.message
    logged = "\n".join(log_lines())
    assert "操作で予期しないエラー（RuntimeError）" in logged
    assert "KeyA" not in logged


async def test_agent_detail_is_passed_through():
    """VAL-HIDE-06：qata-agent の説明は、そのまま通す。"""
    error = QataError(Code.INPUT_FAILED, "画面がロックされている")
    service = make_service(FakeAgent(fail_at=1, error=error))
    await service.create(declared("p", [press(ref("k"))], KP))
    got = await refused(service.run("p", {"k": "KeyA"}))
    assert got.message.endswith("input_failed\n画面がロックされている")
