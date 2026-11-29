"""qata-agent を呼ぶところ（やり取り・つなぐときの失敗・待つ時間）。

qata-agent は偽物で置き換える。

図や表は docs/design/agent-client.md（AGT-SEQ・AGT-CAUSE・AGT-RANGE）。
"""

from __future__ import annotations

import anyio
import httpx
import pytest

from qata_server.agent import AgentClient, client, response
from qata_server.errors import Code

from ..conftest import fake_agent, free_port, png_bytes, png_response, problem_response
from .conftest import PLACE, answering, failure

pytestmark = pytest.mark.anyio


# ---- AGT-SEQ：やり取り ----


async def test_returns_png_from_get_screenshot():
    """AGT-SEQ-01、AGT-COMB-01：GET /screenshot を呼び、PNG をそのまま返す。"""
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return png_response()

    client = AgentClient("http://127.0.0.1:8000", transport=fake_agent(handler))
    assert await client.get_screenshot() == png_bytes()
    assert seen[0].method == "GET"
    assert str(seen[0].url) == "http://127.0.0.1:8000/screenshot"
    assert seen[0].headers["accept"] == "image/png"


async def test_agent_url_may_have_a_path():
    """BOOT-RANGE-06：場所に道があれば、その後ろに /screenshot を付ける。"""
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return png_response()

    client = AgentClient(
        "http://agent.example:9000/qata/", transport=fake_agent(handler)
    )
    await client.get_screenshot()
    assert seen == ["http://agent.example:9000/qata/screenshot"]


async def test_agent_error_becomes_tool_failure():
    """AGT-SEQ-02：qata-agent のエラーは ToolFailure にして投げる。"""
    exc = await failure(answering(problem_response("screenshot_failed", 503, "x")))
    assert exc.code == Code.SCREENSHOT_FAILED


async def test_transport_failure_becomes_tool_failure():
    """AGT-SEQ-03：つながらないなどは ToolFailure にして投げる。"""

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    exc = await failure(AgentClient(transport=fake_agent(handler)))
    assert exc.code == Code.AGENT_UNREACHABLE


# ---- AGT-CAUSE：つなぐ・読むときの失敗 ----


def raising(exc_type: type[httpx.TransportError]) -> AgentClient:
    def handler(request: httpx.Request) -> httpx.Response:
        raise exc_type("x", request=request)

    return AgentClient(transport=fake_agent(handler))


@pytest.mark.parametrize(
    "exc_type",
    [
        pytest.param(httpx.ConnectError, id="AGT-CAUSE-01"),
        pytest.param(httpx.ConnectTimeout, id="AGT-CAUSE-02"),
    ],
)
async def test_connect_failure_is_agent_unreachable(
    exc_type: type[httpx.TransportError],
):
    """AGT-CAUSE-01、AGT-CAUSE-02：つなげなければ agent_unreachable。場所を書く。"""
    exc = await failure(raising(exc_type))
    assert exc.code == Code.AGENT_UNREACHABLE
    assert exc.message == f"{PLACE}につながらない"


@pytest.mark.parametrize("exc_type", [httpx.ReadError, httpx.WriteError])
async def test_connection_dropped_is_agent_unreachable(
    exc_type: type[httpx.TransportError],
):
    """AGT-CAUSE-03：途中で切れたら agent_unreachable。"""
    exc = await failure(raising(exc_type))
    assert exc.code == Code.AGENT_UNREACHABLE
    assert exc.message == f"{PLACE}とのつながりが途中で切れた"


@pytest.mark.parametrize(
    "exc_type", [httpx.ReadTimeout, httpx.WriteTimeout, httpx.PoolTimeout]
)
async def test_read_timeout_is_agent_timeout(exc_type: type[httpx.TransportError]):
    """AGT-CAUSE-04：一回の読み書きが上限を超えたら agent_timeout。"""
    exc = await failure(raising(exc_type))
    assert exc.code == Code.AGENT_TIMEOUT
    assert exc.message == f"{PLACE}が 15 秒のうちに応答しない"


class SlowAgent(httpx.AsyncBaseTransport):
    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        await anyio.sleep(10)
        return png_response()


async def test_whole_call_has_a_deadline():
    """AGT-CAUSE-05、AGT-RANGE-03：全体の上限を過ぎたら agent_timeout。"""
    client = AgentClient(timeout=0.2, transport=SlowAgent())
    with anyio.fail_after(5):
        exc = await failure(client)
    assert exc.code == Code.AGENT_TIMEOUT
    assert "0.2 秒" in exc.message


async def test_unreadable_response_names_the_kind():
    """AGT-CAUSE-06：HTTP として読めなければ、例外の種類を書く。"""
    exc = await failure(raising(httpx.RemoteProtocolError))
    assert exc.code == Code.AGENT_ERROR
    assert exc.message == f"{PLACE}の応答を読めない（RemoteProtocolError）"


async def test_invalid_url_at_call_is_agent_error():
    """AGT-CAUSE-07：呼ぶときに場所が URL として使えなければ agent_error。"""
    client = AgentClient()
    client.base_url = "http://127.0.0.1:abc"
    exc = await failure(client)
    assert exc.code == Code.AGENT_ERROR
    assert exc.message == (
        "qata-agent（http://127.0.0.1:abc）の場所を URL として使えない（InvalidURL）"
    )


async def test_other_exceptions_are_not_caught():
    """AGT-CAUSE-09：httpx のものでない例外は、受けずに投げる。"""

    def handler(request: httpx.Request) -> httpx.Response:
        raise RuntimeError("bug")

    with pytest.raises(RuntimeError):
        await AgentClient(transport=fake_agent(handler)).get_screenshot()


async def test_nothing_listening_is_agent_unreachable():
    """AGT-CAUSE-01：本物の通信で、待ち受けていないポートを呼ぶ。"""
    client = AgentClient(f"http://127.0.0.1:{free_port()}", timeout=10)
    exc = await failure(client)
    assert exc.code == Code.AGENT_UNREACHABLE


# ---- AGT-RANGE：上限の値 ----


def test_limits():
    """AGT-RANGE-01、AGT-RANGE-02、AGT-RANGE-03、AGT-RANGE-04：上限の値。"""
    assert response.MAX_PNG_BYTES == 64 * 1024 * 1024
    assert response.MAX_PROBLEM_BYTES == 64 * 1024
    assert client.DEFAULT_TIMEOUT == 15
    assert client.CONNECT_TIMEOUT == 5


@pytest.mark.parametrize(
    ("timeout", "connect"),
    [
        pytest.param(15.0, 5.0, id="AGT-RANGE-04"),
        pytest.param(2.0, 2.0, id="AGT-RANGE-04-short"),
    ],
)
async def test_connect_timeout(timeout: float, connect: float):
    """AGT-RANGE-03、AGT-RANGE-04

    つなぐまでは 5 秒。全体のほうが短ければ全体の秒数。
    """
    seen: list[dict[str, float]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.extensions["timeout"])
        return png_response()

    await AgentClient(timeout=timeout, transport=fake_agent(handler)).get_screenshot()
    assert seen[0]["connect"] == connect
    assert seen[0]["read"] == timeout
