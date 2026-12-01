"""道具 take_screenshot。MCP のクライアントから、同じプロセスの中で呼ぶ。

図や表は docs/design/take-screenshot.md。
"""

from __future__ import annotations

import base64
from collections.abc import Callable

import httpx
import pytest
from mcp import Client
from mcp.types import CallToolResult, ImageContent, TextContent

from qata_server.agent import AgentClient
from qata_server.errors import Code, QataError
from qata_server.mcp import create_mcp_server
from qata_server.mcp.tools.screenshot import take_screenshot

from ..conftest import fake_agent, png_bytes

pytestmark = pytest.mark.anyio


class FakeSource:
    def __init__(self, result: bytes | Exception) -> None:
        self.result = result
        self.calls = 0

    async def get_screenshot(self) -> bytes:
        self.calls += 1
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


async def call(
    source: FakeSource, arguments: dict[str, object] | None = None
) -> CallToolResult:
    async with Client(create_mcp_server(source)) as client:
        return await client.call_tool("take_screenshot", arguments or {})


def error_lines(result: CallToolResult) -> list[str]:
    assert result.is_error is True
    assert len(result.content) == 1
    content = result.content[0]
    assert isinstance(content, TextContent)
    return content.text.split("\n")


async def test_lists_take_screenshot():
    """SHOT-LIST-01、SHOT-LIST-02、SHOT-LIST-03

    道具に take_screenshot があり（名前の順に並ぶ）、形は契約どおり。
    """
    async with Client(create_mcp_server(FakeSource(png_bytes()))) as client:
        tools = (await client.list_tools()).tools
    names = [tool.name for tool in tools]
    assert names == sorted(names)
    assert {"press_key", "take_screenshot", "tap_screen"} <= set(names)
    tool = tools[names.index("take_screenshot")]
    assert tool.description
    assert "全モニター" in tool.description
    assert tool.input_schema == {
        "type": "object",
        "properties": {},
        "additionalProperties": False,
    }


async def test_returns_one_png_image():
    """SHOT-SEQ-01、SHOT-FORM-01、SHOT-ARGS-02：撮れたら、PNG の画像を一つだけ返す。"""
    source = FakeSource(png_bytes())
    result = await call(source, {})
    assert result.is_error is False
    assert len(result.content) == 1
    image = result.content[0]
    assert isinstance(image, ImageContent)
    assert image.mime_type == "image/png"
    assert base64.b64decode(image.data) == png_bytes()
    assert source.calls == 1


async def test_no_arguments_takes_screenshot():
    """SHOT-ARGS-01：arguments を省いても撮る。"""
    source = FakeSource(png_bytes())
    result = await take_screenshot(source, None)
    assert result.is_error is False
    assert source.calls == 1


@pytest.mark.parametrize(
    "code",
    [
        Code.AGENT_UNREACHABLE,
        Code.AGENT_TIMEOUT,
        Code.AGENT_ERROR,
        Code.SCREENSHOT_FAILED,
    ],
)
async def test_failure_puts_code_on_first_line(code: Code):
    """SHOT-SEQ-02、SHOT-FORM-02、SHOT-CAUSE-03

    一行目に code、二行目から説明をそのまま。
    """
    result = await call(FakeSource(QataError(code, "説明の一行目\n説明の二行目")))
    assert error_lines(result) == [str(code), "説明の一行目", "説明の二行目"]


async def test_unexpected_error_is_internal_error_without_detail():
    """SHOT-SEQ-04、SHOT-FORM-03、SHOT-CAUSE-04：予期しない例外は、説明を付けない。"""
    result = await call(FakeSource(RuntimeError("中の様子 C:\\secret")))
    assert error_lines(result) == ["internal_error"]


@pytest.mark.parametrize(
    ("arguments", "names"),
    [
        pytest.param({"monitor": 1}, "monitor", id="SHOT-ARGS-03-one"),
        pytest.param({"b": 1, "a": None}, "a, b", id="SHOT-ARGS-03-sorted"),
    ],
)
async def test_arguments_are_rejected_without_calling_agent(
    arguments: dict[str, object], names: str
):
    """SHOT-SEQ-03、SHOT-ARGS-03、SHOT-CAUSE-01

    引数があれば、qata-agent を呼ばずに断る。
    """
    source = FakeSource(png_bytes())
    result = await call(source, arguments)
    assert error_lines(result) == [
        "invalid_arguments",
        f"take_screenshot は引数を取らない：{names}",
    ]
    assert source.calls == 0


async def test_unknown_tool_is_a_protocol_error():
    """SHOT-CAUSE-02：ない道具の名前は、道具の結果でなくプロトコルのエラー。"""
    async with Client(create_mcp_server(FakeSource(png_bytes()))) as client:
        with pytest.raises(Exception, match="Unknown tool: click"):
            await client.call_tool("click", {})


# ---- LOG-EVENT：道具の口のログ（docs/design/logging.md） ----

Lines = Callable[[], list[str]]


def events(log_lines: Lines) -> list[str]:
    """時刻とアプリの名前を除いた「レベル ロガー 文 文脈」の並び。"""
    parts = [line.split(" ", 4) for line in log_lines()]
    return [f"{level} {rest}" for _, _, level, _, rest in parts]


@pytest.mark.parametrize(
    ("result", "last"),
    [
        pytest.param(
            png_bytes(),
            "INFO qata_server.mcp.server ツールが結果を返した"
            " operation=take_screenshot",
            id="LOG-EVENT-02",
        ),
        pytest.param(
            QataError(Code.AGENT_ERROR, "説明"),
            "INFO qata_server.mcp.server ツールがエラーを返した"
            " operation=take_screenshot code=agent_error",
            id="LOG-EVENT-03",
        ),
    ],
)
async def test_tool_logs_call_and_return(
    log_lines: Lines, result: bytes | Exception, last: str
):
    """LOG-EVENT-01、LOG-EVENT-02、LOG-EVENT-03

    口の入りと出を、道具の名前と code で出す。
    """
    await call(FakeSource(result))
    assert events(log_lines) == [
        "INFO qata_server.mcp.server ツールが呼ばれた operation=take_screenshot",
        last,
    ]


async def test_invalid_arguments_are_logged_with_code(log_lines: Lines):
    """LOG-EVENT-03：引数の誤りも、エラーの結果として code を出す。"""
    await call(FakeSource(png_bytes()), {"monitor": 1})
    assert events(log_lines)[-1].endswith("code=invalid_arguments")


async def test_unexpected_error_logs_stack_once(log_lines: Lines):
    """LOG-EVENT-04：予期しない例外は error で、スタックを一回だけ出す。"""
    await call(FakeSource(RuntimeError("中の様子")))
    lines = events(log_lines)
    assert lines[-1].startswith(
        "ERROR qata_server.mcp.server ツールで予期しないエラー"
        " operation=take_screenshot code=internal_error\\nTraceback"
    )
    assert "\n".join(lines).count("Traceback") == 1


async def test_unknown_tool_is_not_logged(log_lines: Lines):
    """LOG-EVENT-05：ない道具の名前は、ログに出さない。"""
    async with Client(create_mcp_server(FakeSource(png_bytes()))) as client:
        with pytest.raises(Exception, match="Unknown tool"):
            await client.call_tool("secret-like-name", {})
    assert not [line for line in log_lines() if "secret-like-name" in line]


async def test_agent_failure_is_debug_with_operation(log_lines: Lines):
    """LOG-EVENT-06：qata-agent の失敗の様子は debug で、場所の URL は出さない。"""

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    source = AgentClient("http://127.0.0.1:8000", transport=fake_agent(handler))
    async with Client(create_mcp_server(source)) as client:
        await client.call_tool("take_screenshot", {})
    lines = events(log_lines)
    assert (
        "DEBUG qata_server.agent.client qata-agent につながらない："
        "ConnectError('refused') operation=take_screenshot"
    ) in lines
    assert not [line for line in lines if "127.0.0.1:8000" in line]


@pytest.mark.anyio
async def test_screenshot_argument_names_are_cut():
    """SHOT-ARGS-03：渡した引数の名前は、40 文字・5 個までに切って説明に載せる。"""
    arguments = {f"{i}" + "x" * 50: 1 for i in range(6)}
    async with Client(create_mcp_server(FakeSource(png_bytes()))) as client:
        result = await client.call_tool("take_screenshot", arguments)
    assert result.is_error is True
    first = result.content[0]
    assert isinstance(first, TextContent)
    assert "ほか 1 個" in first.text
    assert "…" in first.text
