"""待つ操作の引数と、待つ部品。図や表は docs/design/wait.md。"""

from __future__ import annotations

from typing import Any

import pytest

from qata_server.errors import Code, QataError
from qata_server.operations.execute import prepare
from qata_server.operations.model import parse_wait_arguments
from qata_server.operations.wait import wait_at_least

from ..procedures.fakes import FakeClock

GIVEN = "ひみつ-secret"


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        pytest.param(1, 1, id="WAIT-RANGE-01-lower-bound"),
        pytest.param(60000, 60000, id="WAIT-RANGE-01-upper-bound"),
        pytest.param(1500, 1500, id="WAIT-ARGS-05"),
        pytest.param(1000.0, 1000, id="WAIT-RANGE-02-integral-float"),
    ],
)
def test_valid_milliseconds(value: Any, expected: int):
    """WAIT-RANGE-01、WAIT-RANGE-02、WAIT-ARGS-05：範囲の中の整数は受け付ける。"""
    assert parse_wait_arguments({"milliseconds": value}) == expected


def message_of(arguments: dict[str, Any] | None) -> str:
    with pytest.raises(QataError) as info:
        parse_wait_arguments(arguments)
    assert info.value.code == Code.INVALID_ARGUMENTS
    return info.value.message


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        pytest.param(
            {"milliseconds": 1, "seconds": 1},
            "wait が取らない引数：seconds",
            id="WAIT-ARGS-01",
        ),
        pytest.param(
            {"seconds": 1}, "wait が取らない引数：seconds", id="WAIT-ARGS-01-instead"
        ),
        pytest.param({}, "wait には引数 milliseconds が要る", id="WAIT-ARGS-02"),
        pytest.param(None, "wait には引数 milliseconds が要る", id="WAIT-ARGS-02-none"),
    ],
)
def test_arguments_are_checked_in_order(arguments: Any, message: str):
    """WAIT-ARGS-01、WAIT-ARGS-02：取らない引数が先、ないのが次。"""
    assert message_of(arguments) == message


@pytest.mark.parametrize(
    "value",
    [
        pytest.param(1.5, id="WAIT-ARGS-03-fraction"),
        pytest.param(GIVEN, id="WAIT-ARGS-03-string"),
        pytest.param("1000", id="WAIT-ARGS-03-digits-string"),
        pytest.param(True, id="WAIT-ARGS-03-bool"),
        pytest.param(None, id="WAIT-ARGS-03-null"),
        pytest.param([1], id="WAIT-RANGE-02-list"),
    ],
)
def test_not_integer(value: Any):
    """WAIT-ARGS-03、WAIT-RANGE-02：整数でないものは断る。渡した値は説明に載せない。"""
    message = message_of({"milliseconds": value})
    assert message == "milliseconds は、整数で渡す（ミリ秒）"
    assert GIVEN not in message


@pytest.mark.parametrize(
    "value",
    [
        pytest.param(0, id="WAIT-ARGS-04-zero"),
        pytest.param(60001, id="WAIT-ARGS-04-over"),
        pytest.param(-1, id="WAIT-ARGS-04-negative"),
        pytest.param(10**30, id="WAIT-RANGE-01-huge"),
    ],
)
def test_out_of_range(value: int):
    """WAIT-ARGS-04、WAIT-RANGE-01：範囲の外は断る。"""
    message = message_of({"milliseconds": value})
    assert message == "milliseconds は、1〜60000 の整数で渡す（ミリ秒）"


def test_prepare_keeps_milliseconds():
    """WAIT-ARGS-05：確かめた操作は、待つ時間を持つ。"""
    step = prepare("wait", {"milliseconds": 250}, [])
    assert (step.name, step.milliseconds) == ("wait", 250)


@pytest.mark.anyio
async def test_waits_at_least_the_time():
    """WAIT-RUN-01：時計が早く起きても、足りない分を待ち直し、短くは待たない。"""
    clock = FakeClock(early=0.4)
    await wait_at_least(1000, clock)
    assert clock.time >= 1.0
    assert len(clock.slept) > 1  # 早く起きたので、待ち直した


@pytest.mark.anyio
async def test_waits_exact_when_clock_is_exact():
    """WAIT-RUN-01：時計が正確なら、一度の眠りで足りる。"""
    clock = FakeClock()
    await wait_at_least(1500, clock)
    assert clock.slept == [1.5]
