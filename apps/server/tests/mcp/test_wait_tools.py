"""手順の中の wait を、MCP のツールとして見る。図や表は docs/design/wait.md。"""

from __future__ import annotations

import json
from typing import Any

import pytest
from mcp import Client
from mcp.shared.exceptions import MCPError
from mcp.types import CallToolResult, TextContent

from qata_server.mcp import create_mcp_server
from qata_server.operations.key_names import key_names
from qata_server.procedures.schema import procedure_input_schema

from ..procedures.fakes import OPS, FakeClock, make_backend

pytestmark = pytest.mark.anyio

EXAMPLE: dict[str, Any] = {
    "name": "メモ帳に a を入れて待つ",
    "operations": [
        {"operation": "tap_screen", "arguments": {"x": 200, "y": 300}},
        {"operation": "wait", "arguments": {"milliseconds": 1500}},
        {"operation": "press_key", "arguments": {"key": "KeyA"}},
    ],
}


def text_of(result: CallToolResult) -> str:
    content = result.content[0]
    assert isinstance(content, TextContent)
    return content.text


async def call(backend: Any, tool: str, arguments: dict[str, Any] | None = None):
    async with Client(create_mcp_server(backend)) as client:
        return await client.call_tool(tool, arguments)


async def test_tools_list_has_wait_only_inside_procedures():
    """WAIT-LIST-01、WAIT-LIST-02、WAIT-LIST-03

    wait の形は手順の inputSchema の中だけ。wait というツールはない。
    """
    async with Client(create_mcp_server(make_backend())) as client:
        tools = {t.name: t for t in (await client.list_tools()).tools}
    assert "wait" not in tools
    expected = procedure_input_schema(key_names())
    for name in ("create_procedure", "update_procedure"):
        assert tools[name].input_schema == expected
    wait_shape = expected["properties"]["operations"]["items"]["oneOf"][3]
    # 値の形が先で、パラメータの参照が後（要件 0009）
    literal = wait_shape["properties"]["arguments"]["properties"]["milliseconds"][
        "oneOf"
    ][0]
    assert literal == {"type": "integer", "minimum": 1, "maximum": 60000}
    for name in ("take_screenshot", "press_key", "tap_screen", "run_procedure"):
        assert "wait" not in json.dumps(tools[name].input_schema)


async def test_wait_tool_is_unknown():
    """WAIT-LIST-02：wait というツールを呼ぶと、ないツールとして断る。"""
    async with Client(create_mcp_server(make_backend())) as client:
        with pytest.raises(MCPError):
            await client.call_tool("wait", {"milliseconds": 10})


async def test_save_and_get_example_with_wait():
    """WAIT-SAVE-02、WAIT-RUN-04

    wait を入れた手順を保存でき、同じ中身が返り、再生で個数に数える。
    """
    backend = make_backend(clock=FakeClock())
    created = await call(backend, "create_procedure", EXAMPLE)
    assert text_of(created) == "手順 メモ帳に a を入れて待つ を保存した（操作 3 個）"
    got = await call(backend, "get_procedure", {"name": EXAMPLE["name"]})
    assert json.loads(text_of(got)) == EXAMPLE
    run = await call(backend, "run_procedure", {"name": EXAMPLE["name"]})
    assert run.is_error is False
    assert text_of(run) == "手順 メモ帳に a を入れて待つ を再生した（操作 3 個）"
    assert len(run.content) == 1  # wait は画像を足さない


BAD: list[Any] = [
    pytest.param({}, id="WAIT-SAVE-01-missing"),
    pytest.param({"milliseconds": 0}, id="WAIT-SAVE-01-zero"),
    pytest.param({"milliseconds": 60001}, id="WAIT-SAVE-01-over"),
    pytest.param({"milliseconds": -5}, id="WAIT-SAVE-01-negative"),
    pytest.param({"milliseconds": 1.5}, id="WAIT-SAVE-01-fraction"),
    pytest.param({"milliseconds": "1000"}, id="WAIT-SAVE-01-string"),
    pytest.param({"milliseconds": 10, "seconds": 1}, id="WAIT-SAVE-01-extra"),
]


@pytest.mark.parametrize("arguments", BAD)
@pytest.mark.parametrize("tool", ["create_procedure", "update_procedure"])
async def test_bad_wait_is_refused_with_position(tool: str, arguments: dict[str, Any]):
    """WAIT-SAVE-01、WAIT-CAUSE-01

    何番目の操作かを説明に入れて invalid_arguments。保存しない。
    """
    backend = make_backend()
    if tool == "update_procedure":
        await call(backend, "create_procedure", {"name": "p", "operations": [OPS[1]]})
    args = {
        "name": "p",
        "operations": [OPS[1], {"operation": "wait", "arguments": arguments}],
    }
    result = await call(backend, tool, args)
    assert result.is_error is True
    lines = text_of(result).splitlines()
    assert lines[0] == "invalid_arguments"
    assert lines[1].startswith("operations の 2 番目の操作：")
    stored = await call(backend, "list_procedures")
    expected = 1 if tool == "update_procedure" else 0
    assert len(json.loads(text_of(stored))["procedures"]) == expected
    if expected:
        got = await call(backend, "get_procedure", {"name": "p"})
        assert json.loads(text_of(got))["operations"] == [OPS[1]]


async def test_operation_count_includes_wait():
    """WAIT-RANGE-03：wait も操作の個数（1〜100 個）に数える。"""
    wait = {"operation": "wait", "arguments": {"milliseconds": 1}}
    backend = make_backend()
    ok = await call(
        backend, "create_procedure", {"name": "a", "operations": [wait] * 100}
    )
    assert text_of(ok) == "手順 a を保存した（操作 100 個）"
    over = await call(
        backend, "create_procedure", {"name": "b", "operations": [wait] * 101}
    )
    assert over.is_error is True
    assert text_of(over).splitlines()[0] == "invalid_arguments"
