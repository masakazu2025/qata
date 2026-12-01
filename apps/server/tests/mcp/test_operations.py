"""ツール press_key・tap_screen。MCP のクライアントから、同じプロセスの中で呼ぶ。

図や表は docs/design/press-key.md（KEY）、docs/design/tap-screen.md（TAP）と、
docs/design/logging.md の LOG-EVENT。
"""

from __future__ import annotations

from collections.abc import Callable

import pytest
from mcp import Client
from mcp.types import CallToolResult, TextContent

from qata_server.errors import Code, QataError
from qata_server.mcp import create_mcp_server
from qata_server.operations.key_names import key_names

pytestmark = pytest.mark.anyio


class FakeAgent:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.pressed: list[str] = []
        self.tapped: list[tuple[int, int]] = []

    async def press_key(self, key: str) -> None:
        self.pressed.append(key)
        if self.error is not None:
            raise self.error

    async def tap(self, x: int, y: int) -> None:
        self.tapped.append((x, y))
        if self.error is not None:
            raise self.error


async def call(
    agent: FakeAgent,
    arguments: dict[str, object] | None = None,
    tool: str = "press_key",
) -> CallToolResult:
    async with Client(create_mcp_server(agent)) as client:
        return await client.call_tool(tool, arguments)


def text_of(result: CallToolResult) -> str:
    assert len(result.content) == 1
    content = result.content[0]
    assert isinstance(content, TextContent)
    return content.text


async def test_lists_press_key_with_contract_schema():
    """KEY-LIST-01、KEY-LIST-02、KEY-LIST-03

    press_key が take_screenshot と並び、inputSchema の enum は契約の一覧そのまま。
    """
    async with Client(create_mcp_server(FakeAgent())) as client:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}
    assert {"press_key", "take_screenshot", "tap_screen"} <= set(tools)
    tool = tools["press_key"]
    assert tool.input_schema == {
        "type": "object",
        "properties": {"key": {"type": "string", "enum": list(key_names())}},
        "required": ["key"],
        "additionalProperties": False,
    }
    assert tool.description
    for words in [
        "キーを一つ押",
        "KeyboardEvent.code",
        "KeyA",
        "大文字と小文字",
        "agent_timeout のときは、キーが押されたか分からない",
    ]:
        assert words in tool.description


@pytest.mark.parametrize("key", ["KeyA", "Digit1", "Space", "Enter", "F5"])
async def test_pressed_key_is_reported_as_text(key: str):
    """KEY-SEQ-01、KEY-FORM-01、KEY-ARGS-05：押せたら、文字を一つだけ返す。"""
    agent = FakeAgent()
    result = await call(agent, {"key": key})
    assert result.is_error is False
    assert text_of(result) == f"キー {key} を押した"
    assert agent.pressed == [key]


@pytest.mark.parametrize(
    "arguments",
    [
        pytest.param(None, id="KEY-ARGS-02-omitted"),
        pytest.param({"key": "Ctrl"}, id="KEY-ARGS-04-modifier"),
        pytest.param({"key": "KeyA", "x": 1}, id="KEY-ARGS-01-extra"),
    ],
)
async def test_invalid_arguments_do_not_call_agent(arguments: dict[str, object] | None):
    """KEY-SEQ-03、KEY-CAUSE-01：引数が誤っていれば、qata-agent を呼ばずに断る。"""
    agent = FakeAgent()
    result = await call(agent, arguments)
    assert result.is_error is True
    assert text_of(result).split("\n")[0] == "invalid_arguments"
    assert agent.pressed == []


@pytest.mark.parametrize(
    "code",
    [
        pytest.param(Code.INPUT_FAILED, id="KEY-CAUSE-02"),
        pytest.param(Code.AGENT_UNREACHABLE, id="KEY-CAUSE-03-unreachable"),
        pytest.param(Code.AGENT_TIMEOUT, id="KEY-CAUSE-03-timeout"),
        pytest.param(Code.AGENT_ERROR, id="KEY-CAUSE-03"),
    ],
)
async def test_failure_puts_code_on_first_line(code: Code):
    """KEY-SEQ-02、KEY-FORM-02：一行目に code、二行目から説明をそのまま。"""
    agent = FakeAgent(QataError(code, "説明の一行目\n説明の二行目"))
    result = await call(agent, {"key": "KeyA"})
    assert result.is_error is True
    assert text_of(result) == f"{code}\n説明の一行目\n説明の二行目"


async def test_unexpected_error_is_internal_error_without_detail():
    """KEY-SEQ-04、KEY-FORM-03、KEY-CAUSE-04：予期しない例外は、説明を付けない。"""
    result = await call(FakeAgent(RuntimeError("中の様子")), {"key": "KeyA"})
    assert result.is_error is True
    assert text_of(result) == "internal_error"


# ---- tap_screen（TAP） ----


async def tap(agent: FakeAgent, arguments: dict[str, object] | None) -> CallToolResult:
    return await call(agent, arguments, tool="tap_screen")


async def test_lists_tap_screen():
    """TAP-LIST-01、TAP-LIST-02、TAP-LIST-03

    tap_screen が take_screenshot・press_key と並び、inputSchema は x・y だけの整数。
    """
    async with Client(create_mcp_server(FakeAgent())) as client:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}
    assert {"press_key", "take_screenshot", "tap_screen"} <= set(tools)
    tool = tools["tap_screen"]
    assert tool.input_schema == {
        "type": "object",
        "properties": {
            "x": {"type": "integer", "minimum": 0},
            "y": {"type": "integer", "minimum": 0},
        },
        "required": ["x", "y"],
        "additionalProperties": False,
    }
    assert tool.description
    for words in [
        "位置を一つタップ",
        "take_screenshot の画像の画素",
        "左上が (0, 0)",
        "x は右・y は下",
        "position_out_of_screen",
        "agent_timeout のときは、タップされたか分からない",
        "呼び直すと、二回タップすることがある",
    ]:
        assert words in tool.description


@pytest.mark.parametrize(
    ("arguments", "position"),
    [
        pytest.param({"x": 120, "y": 45}, (120, 45), id="TAP-SEQ-01"),
        pytest.param({"x": 0, "y": 0}, (0, 0), id="TAP-ARGS-05-origin"),
        pytest.param({"x": 3.0, "y": 4}, (3, 4), id="TAP-ARGS-05-float"),
    ],
)
async def test_tapped_position_is_reported_as_text(
    arguments: dict[str, object], position: tuple[int, int]
):
    """TAP-SEQ-01、TAP-FORM-01、TAP-ARGS-05：タップできたら、文字を一つだけ返す。"""
    agent = FakeAgent()
    result = await tap(agent, arguments)
    assert result.is_error is False
    assert text_of(result) == f"位置 ({position[0]}, {position[1]}) をタップした"
    assert agent.tapped == [position]


@pytest.mark.parametrize(
    "arguments",
    [
        pytest.param(None, id="TAP-ARGS-02-omitted"),
        pytest.param({"x": 1}, id="TAP-ARGS-02-no-y"),
        pytest.param({"x": -1, "y": 0}, id="TAP-ARGS-04-negative"),
        pytest.param({"x": 1.5, "y": 0}, id="TAP-ARGS-03-fraction"),
        pytest.param({"x": "10", "y": 0}, id="TAP-ARGS-03-text"),
        pytest.param({"x": 1, "y": 2, "z": 3}, id="TAP-ARGS-01-extra"),
    ],
)
async def test_invalid_tap_arguments_do_not_call_agent(
    arguments: dict[str, object] | None,
):
    """TAP-SEQ-03、TAP-CAUSE-01：引数が誤っていれば、qata-agent を呼ばずに断る。"""
    agent = FakeAgent()
    result = await tap(agent, arguments)
    assert result.is_error is True
    assert text_of(result).split("\n")[0] == "invalid_arguments"
    assert agent.tapped == []


@pytest.mark.parametrize(
    "code",
    [
        pytest.param(Code.INPUT_FAILED, id="TAP-CAUSE-02"),
        pytest.param(Code.POSITION_OUT_OF_SCREEN, id="TAP-CAUSE-03"),
        pytest.param(Code.AGENT_UNREACHABLE, id="TAP-CAUSE-04-unreachable"),
        pytest.param(Code.AGENT_TIMEOUT, id="TAP-CAUSE-04-timeout"),
        pytest.param(Code.AGENT_ERROR, id="TAP-CAUSE-04"),
    ],
)
async def test_tap_failure_puts_code_on_first_line(code: Code):
    """TAP-SEQ-02、TAP-FORM-02：一行目に code、二行目から説明をそのまま。"""
    agent = FakeAgent(QataError(code, "説明の一行目\n説明の二行目"))
    result = await tap(agent, {"x": 1, "y": 2})
    assert result.is_error is True
    assert text_of(result) == f"{code}\n説明の一行目\n説明の二行目"
    assert agent.tapped == [(1, 2)]


async def test_tap_unexpected_error_is_internal_error_without_detail():
    """TAP-SEQ-04、TAP-FORM-03、TAP-CAUSE-05：予期しない例外は、説明を付けない。"""
    result = await tap(FakeAgent(RuntimeError("中の様子")), {"x": 1, "y": 2})
    assert result.is_error is True
    assert text_of(result) == "internal_error"


# ---- LOG-EVENT：ツールの口のログ ----


def events(log_lines: Callable[[], list[str]]) -> list[str]:
    """時刻とアプリの名前を除いた「レベル ロガー 文 文脈」の並び（info から）。"""
    parts = [line.split(" ", 4) for line in log_lines()]
    return [f"{level} {rest}" for _, _, level, _, rest in parts if level != "DEBUG"]


async def test_tool_logs_call_and_return(log_lines: Callable[[], list[str]]):
    """LOG-EVENT-01、LOG-EVENT-02：press_key の口の入りと出を、ツールの名前で出す。"""
    await call(FakeAgent(), {"key": "KeyA"})
    assert events(log_lines) == [
        "INFO qata_server.mcp.server ツールが呼ばれた operation=press_key",
        "INFO qata_server.mcp.server ツールが結果を返した operation=press_key",
    ]


async def test_failure_logs_code(log_lines: Callable[[], list[str]]):
    """LOG-EVENT-03：エラーの結果は code を出す。一覧にない値はログにも出さない。"""
    await call(FakeAgent(), {"key": "secret-like-value"})
    lines = log_lines()
    assert events(log_lines)[-1] == (
        "INFO qata_server.mcp.server ツールがエラーを返した"
        " operation=press_key code=invalid_arguments"
    )
    assert not [line for line in lines if "secret-like-value" in line]


async def test_tap_logs_code_without_rejected_value(
    log_lines: Callable[[], list[str]],
):
    """LOG-EVENT-01、LOG-EVENT-03：tap_screen の誤った値は、ログにも出さない。"""
    await tap(FakeAgent(), {"x": "secret-like-value", "y": 0})
    assert events(log_lines) == [
        "INFO qata_server.mcp.server ツールが呼ばれた operation=tap_screen",
        "INFO qata_server.mcp.server ツールがエラーを返した"
        " operation=tap_screen code=invalid_arguments",
    ]
    assert not [line for line in log_lines() if "secret-like-value" in line]
