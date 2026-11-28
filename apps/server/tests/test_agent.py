"""qata-agent を呼ぶところ。qata-agent は偽物で置き換える。"""

from __future__ import annotations

import socket

import anyio
import httpx
import pytest

from qata_server.agent import AgentClient, normalize_agent_url
from qata_server.errors import Code, ToolFailure

from .conftest import fake_agent, png_bytes, png_response, problem_response

pytestmark = pytest.mark.anyio


async def failure(client: AgentClient) -> ToolFailure:
    with pytest.raises(ToolFailure) as info:
        await client.get_screenshot()
    return info.value


async def test_returns_png_from_get_screenshot():
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return png_response()

    client = AgentClient("http://127.0.0.1:8000", transport=fake_agent(handler))
    assert await client.get_screenshot() == png_bytes()
    assert seen[0].method == "GET"
    assert str(seen[0].url) == "http://127.0.0.1:8000/screenshot"


async def test_agent_url_may_have_a_path():
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return png_response()

    client = AgentClient(
        "http://agent.example:9000/qata/", transport=fake_agent(handler)
    )
    await client.get_screenshot()
    assert seen == ["http://agent.example:9000/qata/screenshot"]


async def test_screenshot_failed_keeps_agent_detail():
    def handler(request: httpx.Request) -> httpx.Response:
        return problem_response("screenshot_failed", 503, "画面がロックされている")

    exc = await failure(AgentClient(transport=fake_agent(handler)))
    assert exc.code == Code.SCREENSHOT_FAILED
    assert exc.message == "画面がロックされている"


async def test_screenshot_failed_without_detail():
    def handler(request: httpx.Request) -> httpx.Response:
        return problem_response("screenshot_failed", 503)

    exc = await failure(AgentClient(transport=fake_agent(handler)))
    assert exc.code == Code.SCREENSHOT_FAILED
    assert exc.message


@pytest.mark.parametrize(
    ("code", "status"),
    [
        ("client_not_allowed", 403),
        ("not_found", 404),
        ("method_not_allowed", 405),
        ("internal_error", 500),
    ],
)
async def test_other_agent_errors_are_agent_error(code: str, status: int):
    def handler(request: httpx.Request) -> httpx.Response:
        return problem_response(code, status)

    exc = await failure(AgentClient(transport=fake_agent(handler)))
    assert exc.code == Code.AGENT_ERROR
    assert f"HTTP {status}" in exc.message
    assert code in exc.message


async def test_error_that_is_not_a_problem_is_agent_error():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(502, text="Bad Gateway")

    exc = await failure(AgentClient(transport=fake_agent(handler)))
    assert exc.code == Code.AGENT_ERROR
    assert "HTTP 502" in exc.message


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(
            200, content=b"not a png", headers={"content-type": "image/png"}
        ),
        httpx.Response(
            200, content=png_bytes(), headers={"content-type": "text/plain"}
        ),
    ],
)
async def test_success_that_is_not_png_is_agent_error(response: httpx.Response):
    exc = await failure(AgentClient(transport=fake_agent(lambda request: response)))
    assert exc.code == Code.AGENT_ERROR


async def test_redirect_is_not_followed():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"location": "http://elsewhere.example/"})

    exc = await failure(AgentClient(transport=fake_agent(handler)))
    assert exc.code == Code.AGENT_ERROR


async def test_connect_error_is_agent_unreachable():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    exc = await failure(
        AgentClient("http://127.0.0.1:8000", transport=fake_agent(handler))
    )
    assert exc.code == Code.AGENT_UNREACHABLE
    assert "http://127.0.0.1:8000" in exc.message


async def test_connection_dropped_is_agent_unreachable():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadError("reset", request=request)

    exc = await failure(AgentClient(transport=fake_agent(handler)))
    assert exc.code == Code.AGENT_UNREACHABLE


async def test_read_timeout_is_agent_timeout():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    exc = await failure(AgentClient(transport=fake_agent(handler)))
    assert exc.code == Code.AGENT_TIMEOUT


class SlowAgent(httpx.AsyncBaseTransport):
    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        await anyio.sleep(10)
        return png_response()


async def test_whole_call_has_a_deadline():
    client = AgentClient(timeout=0.2, transport=SlowAgent())
    with anyio.fail_after(5):
        exc = await failure(client)
    assert exc.code == Code.AGENT_TIMEOUT
    assert "0.2 秒" in exc.message


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


async def test_nothing_listening_is_agent_unreachable():
    # 本物の通信で、待ち受けていないポートを呼ぶ
    client = AgentClient(f"http://127.0.0.1:{free_port()}", timeout=10)
    exc = await failure(client)
    assert exc.code == Code.AGENT_UNREACHABLE


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("http://127.0.0.1:8000", "http://127.0.0.1:8000"),
        ("http://127.0.0.1:8000/", "http://127.0.0.1:8000"),
        ("https://agent.example/qata/", "https://agent.example/qata"),
    ],
)
def test_normalize_agent_url(url: str, expected: str):
    assert normalize_agent_url(url) == expected


@pytest.mark.parametrize(
    "url",
    ["127.0.0.1:8000", "ftp://127.0.0.1", "http://", "http://h/?a=1", "http://h/#x"],
)
def test_normalize_agent_url_rejects(url: str):
    with pytest.raises(ValueError):
        normalize_agent_url(url)
