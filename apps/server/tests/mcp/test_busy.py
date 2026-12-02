"""再生中の断りを、MCP のツールとして見る。図や表は docs/design/playback.md。"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import anyio
import pytest
from mcp import Client
from mcp.types import CallToolResult, TextContent

from qata_server.mcp import create_mcp_server

from ..procedures.fakes import OPS, FakeAgent, GateClock, make_backend, procedure

pytestmark = pytest.mark.anyio

WAIT: dict[str, Any] = {"operation": "wait", "arguments": {"milliseconds": 20000}}
RUNNING = "procedure_running\n手順 p を再生している。再生が終わってから呼び直す"


def text_of(result: CallToolResult) -> str:
    assert len(result.content) == 1
    content = result.content[0]
    assert isinstance(content, TextContent)
    return content.text


async def call(backend: Any, tool: str, arguments: dict[str, Any] | None = None):
    # 呼び出しごとに別のクライアント（別の MCP クライアントのつもり）
    async with Client(create_mcp_server(backend)) as client:
        return await client.call_tool(tool, arguments)


async def playing(clock: GateClock, agent: FakeAgent):
    backend = make_backend(agent, clock=clock)
    await backend.procedures.create(procedure("p", [WAIT, OPS[1]]))
    await backend.procedures.create(procedure("q", [OPS[1]]))
    return backend


@pytest.mark.parametrize(
    ("tool", "arguments"),
    [
        pytest.param("take_screenshot", {}, id="PLAY-STATE-05-screenshot"),
        pytest.param("press_key", {"key": "KeyA"}, id="PLAY-STATE-05-key"),
        pytest.param("tap_screen", {"x": 0, "y": 0}, id="PLAY-STATE-05-tap"),
        pytest.param("run_procedure", {"name": "p"}, id="PLAY-STATE-07-same"),
        pytest.param("run_procedure", {"name": "q"}, id="PLAY-STATE-07-other"),
        pytest.param("run_procedure", {"name": "none"}, id="PLAY-STATE-07-missing"),
    ],
)
async def test_refused_while_running(tool: str, arguments: dict[str, Any]):
    """PLAY-STATE-05、PLAY-STATE-07、PLAY-FORM-01、PLAY-RACE-04、PLAY-SEQ-01

    別のクライアントからも、すぐ procedure_running で断る。
    """
    clock, agent = GateClock(), FakeAgent()
    backend = await playing(clock, agent)
    async with anyio.create_task_group() as tg:
        tg.start_soon(call, backend, "run_procedure", {"name": "p"})
        await clock.waiting.wait()
        with anyio.fail_after(2):  # 待たずにすぐ返す
            result = await call(backend, tool, arguments)
        assert result.is_error is True
        assert text_of(result) == RUNNING
        assert agent.calls == []
        clock.release.set()


@pytest.mark.parametrize(
    ("tool", "arguments", "code"),
    [
        pytest.param(
            "press_key", {"key": "Nope"}, "invalid_arguments", id="PLAY-STATE-06-key"
        ),
        pytest.param(
            "tap_screen", {"x": -1, "y": 0}, "invalid_arguments", id="PLAY-STATE-06-tap"
        ),
        pytest.param(
            "take_screenshot", {"a": 1}, "invalid_arguments", id="PLAY-STATE-06-shot"
        ),
        pytest.param("run_procedure", {}, "invalid_arguments", id="PLAY-STATE-08"),
    ],
)
async def test_bad_arguments_win_over_running(
    tool: str, arguments: dict[str, Any], code: str
):
    """PLAY-STATE-06、PLAY-STATE-08

    引数の確かめが先なので、再生中でも invalid_arguments。
    """
    clock = GateClock()
    backend = await playing(clock, FakeAgent())
    async with anyio.create_task_group() as tg:
        tg.start_soon(call, backend, "run_procedure", {"name": "p"})
        await clock.waiting.wait()
        result = await call(backend, tool, arguments)
        assert result.is_error is True
        assert text_of(result).splitlines()[0] == code
        clock.release.set()


async def test_saving_tools_are_not_refused_while_running():
    """PLAY-STATE-09：手順を保存するツールは、再生中も、再生中でないときと同じ結果。"""
    clock = GateClock()
    backend = await playing(clock, FakeAgent())
    async with anyio.create_task_group() as tg:
        tg.start_soon(call, backend, "run_procedure", {"name": "p"})
        await clock.waiting.wait()
        listed = await call(backend, "list_procedures")
        assert listed.is_error is False
        assert '"name": "q"' in text_of(listed)
        assert (await call(backend, "get_procedure", {"name": "q"})).is_error is False
        created = await call(backend, "create_procedure", procedure_args("n"))
        assert text_of(created) == "手順 n を保存した（操作 1 個）"
        updated = await call(backend, "update_procedure", procedure_args("n"))
        assert updated.is_error is False
        renamed = await call(
            backend, "rename_procedure", {"name": "n", "new_name": "m"}
        )
        assert renamed.is_error is False
        deleted = await call(backend, "delete_procedure", {"name": "m"})
        assert text_of(deleted) == "手順 m を消した"
        clock.release.set()


def procedure_args(name: str) -> dict[str, Any]:
    return {"name": name, "operations": [OPS[1]]}


async def test_bad_run_arguments_do_not_start_playback():
    """PLAY-STATE-03：引数の誤りの run_procedure は、再生中を作らない。"""
    backend = make_backend(clock=GateClock())
    result = await call(backend, "run_procedure", {})
    assert result.is_error is True
    assert not backend.procedures.playback.is_running
    assert (await call(backend, "take_screenshot")).is_error is False


async def test_refusal_log_names_the_tool(log_lines: Callable[[], list[str]]):
    """LOG-EVENT-19

    断ったログに、ツールの名前と、再生中の手順の名前と code が出る。
    """
    clock = GateClock()
    backend = await playing(clock, FakeAgent())
    async with anyio.create_task_group() as tg:
        tg.start_soon(call, backend, "run_procedure", {"name": "p"})
        await clock.waiting.wait()
        await call(backend, "take_screenshot")
        clock.release.set()
    text = "\n".join(log_lines())
    expected = "再生中なので断った operation=take_screenshot procedure=p"
    assert expected in text
