"""パラメータと values を、MCP のツールから使う。

図や表は docs/design/procedure-values.md。
"""

from __future__ import annotations

import json
from typing import Any

import pytest
from mcp import Client

from qata_server.errors import Code, QataError
from qata_server.mcp import create_mcp_server
from qata_server.operations.key_names import key_names
from qata_server.procedures.schema import procedure_input_schema
from qata_server.procedures.value_schema import RUN_SCHEMA

from ..procedures.fakes import FakeAgent, make_backend
from ..procedures.values_fakes import arguments_of, call, param, press, ref, wait
from .test_procedures import Session, text_of

pytestmark = pytest.mark.anyio

W = arguments_of("W", [wait(ref("ms"))], param("ms"))


async def saved(session: Session, arguments: dict[str, Any]) -> None:
    result = await session.call("create_procedure", arguments)
    assert result.is_error is False, text_of(result)


async def test_input_schemas():
    """VAL-LIST-01、VAL-LIST-02、VAL-LIST-03"""
    async with Client(create_mcp_server(make_backend())) as client:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}
    expected = procedure_input_schema(key_names())
    for name in ("create_procedure", "update_procedure"):
        assert tools[name].input_schema == expected
    assert "parameters" in expected["properties"]
    assert tools["run_procedure"].input_schema == RUN_SCHEMA
    others = ("take_screenshot", "press_key", "tap_screen", "list_procedures")
    for name in (*others, "get_procedure", "rename_procedure", "delete_procedure"):
        shown = json.dumps(tools[name].input_schema)
        assert "values" not in shown
        assert "parameter" not in shown


async def test_descriptions():
    """VAL-LIST-04"""
    async with Client(create_mcp_server(make_backend())) as client:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}
    for name in ("create_procedure", "update_procedure"):
        words = tools[name].description or ""
        for expected in ("parameters", '{"parameter"', "values"):
            assert expected in words
        assert "procedure_values_mismatch" in words
    run = tools["run_procedure"].description or ""
    assert "values" in run
    assert "procedure_values_mismatch" in run


async def test_save_get_list_run():
    """VAL-SAVE-05、VAL-SAVE-07、VAL-RUN-12：受け入れ条件 2・3・8。"""
    session = Session()
    await saved(session, W)
    got = json.loads(text_of(await session.call("get_procedure", {"name": "W"})))
    assert got == W
    assert list(got) == ["name", "parameters", "operations"]
    listed = json.loads(text_of(await session.call("list_procedures")))
    assert listed["procedures"] == [
        {"name": "W", "description": "", "operation_count": 1}
    ]
    ran = await session.call("run_procedure", {"name": "W", "values": {"ms": 1}})
    assert text_of(ran) == "手順 W を再生した（操作 1 個）"
    await saved(session, arguments_of("N", [wait(1)]))
    plain = json.loads(text_of(await session.call("get_procedure", {"name": "N"})))
    assert "parameters" not in plain
    calls: list[dict[str, Any]] = [{"name": "N"}, {"name": "N", "values": {}}]
    for arguments in calls:
        assert (await session.call("run_procedure", arguments)).is_error is False
    extra = await session.call("run_procedure", {"name": "N", "values": {"a": 1}})
    assert text_of(extra).startswith("procedure_values_mismatch\n")


async def test_substituted_values_reach_the_agent_or_are_refused():
    """VAL-RUN-07、VAL-RUN-08：受け入れ条件 5・6。"""
    error = QataError(Code.AGENT_UNREACHABLE, "つながらない")
    session = Session(FakeAgent(fail_at=1, error=error))
    await saved(session, W)
    zero = await session.call("run_procedure", {"name": "W", "values": {"ms": 0}})
    assert text_of(zero).splitlines()[1] == (
        "手順 W の 1 番目の操作（wait）で止まった：invalid_arguments"
    )
    await saved(session, arguments_of("K", [press(ref("key"))], param("key", "string")))
    bad = await session.call(
        "run_procedure", {"name": "K", "values": {"key": "NoSuchKey"}}
    )
    assert "：invalid_arguments" in text_of(bad)
    assert "NoSuchKey" not in text_of(bad)
    good = await session.call("run_procedure", {"name": "K", "values": {"key": "KeyA"}})
    assert text_of(good).splitlines()[1] == (
        "手順 K の 1 番目の操作（press_key）で止まった：agent_unreachable"
    )
    assert session.agent.calls == [("key", "KeyA")]


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        pytest.param({"name": "W", "x": 1}, "取らない引数：x", id="unknown"),
        pytest.param({"values": {}}, "引数 name が要る", id="no-name"),
        pytest.param({"name": 1, "values": 1}, "name は、文字で渡す", id="name"),
        pytest.param({"name": "W", "values": None}, "オブジェクトで", id="null"),
        pytest.param({"name": "W", "values": {"ms": 1.5}}, "文字か整数", id="value"),
        pytest.param(
            {"name": "none", "values": {"ms": ref("ms")}}, "文字か整数", id="reference"
        ),
    ],
)
async def test_run_argument_errors_come_first(arguments: dict[str, Any], message: str):
    """VAL-RUN-01、VAL-CAUSE-02：引数の形の誤りは、再生中・手順があるかより先。"""
    session = Session()
    with session.backend.procedures.playback.begin("other"):
        result = await session.call("run_procedure", arguments)
    assert text_of(result).startswith("invalid_arguments\n")
    assert message in text_of(result)


async def test_save_errors_through_the_tools():
    """VAL-CAUSE-01、VAL-CAUSE-03：一行目の code。"""
    session = Session()
    await saved(session, W)
    bad = await session.call(
        "create_procedure", arguments_of("A", [wait(ref("zz"))], param("ms"))
    )
    assert text_of(bad).startswith("invalid_arguments\n")
    unmatched = await session.call("create_procedure", arguments_of("A", [call("W")]))
    assert text_of(unmatched).startswith("procedure_values_mismatch\n")
