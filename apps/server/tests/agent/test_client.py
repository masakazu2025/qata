import asyncio
import json

import httpx
import pytest

from qata_server.agent.client import AgentClient
from qata_server.errors import (
    AgentBadResponseError,
    AgentProblemError,
    AgentTimeoutError,
    AgentUnreachableError,
)
from tests.conftest import PNG, Recorder, problem

pytestmark = pytest.mark.anyio

URL = "http://127.0.0.1:8101"


def make(recorder: Recorder, timeout: float = 5) -> AgentClient:
    return AgentClient(URL, timeout=timeout, transport=recorder.transport())


async def test_CALL_SEQ_01_機能の名前と引数をそのまま渡し_result_を返す() -> None:
    """CALL-SEQ-01"""
    rec = Recorder()
    result = await make(rec).call("any_function", {"a": [1, {"b": None}]})
    assert result == PNG
    [request] = rec.requests
    assert (request.method, request.url.path) == ("POST", "/call")
    assert json.loads(request.content) == {
        "function": "any_function",
        "arguments": {"a": [1, {"b": None}]},
    }


async def test_CALL_SEQ_02_Problem_Details_は_code_と_detail_を変えずに投げる() -> None:
    """CALL-SEQ-02"""
    rec = Recorder(lambda _r: problem(409, "screen_unavailable", "ロック中"))
    with pytest.raises(AgentProblemError) as caught:
        await make(rec).call("take_screenshot", {})
    assert (caught.value.code, caught.value.detail) == (
        "screen_unavailable",
        "ロック中",
    )


async def test_CALL_SEQ_03_つながらなければ_agent_unreachable_で_URL_を載せる() -> None:
    """CALL-SEQ-03"""

    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    with pytest.raises(AgentUnreachableError) as caught:
        await make(Recorder(refuse)).call("take_screenshot", {})
    assert URL in caught.value.detail
    assert "--agent-url" in caught.value.detail


async def test_CALL_SEQ_03_応答の途中で切れても_agent_unreachable() -> None:
    """CALL-SEQ-03"""

    def cut(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadError("reset", request=request)

    with pytest.raises(AgentUnreachableError):
        await make(Recorder(cut)).call("take_screenshot", {})


async def test_CALL_SEQ_04_待つ時間を超えたら_agent_timeout_で待つのをやめる() -> None:
    """CALL-SEQ-04"""
    cancelled: list[bool] = []

    class Hang(httpx.AsyncBaseTransport):
        async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
            try:
                await asyncio.sleep(30)
            except asyncio.CancelledError:
                cancelled.append(True)
                raise
            return httpx.Response(200)

    client = AgentClient(URL, timeout=0.2, transport=Hang())
    with pytest.raises(AgentTimeoutError) as caught:
        await client.call("take_screenshot", {})
    assert "止まっていない" in caught.value.detail
    assert cancelled == [True]


async def test_CALL_SEQ_05_契約に合わない応答は_agent_bad_response() -> None:
    """CALL-SEQ-05"""
    rec = Recorder(lambda _r: httpx.Response(200, text="<html>"))
    with pytest.raises(AgentBadResponseError):
        await make(rec).call("take_screenshot", {})


async def test_CALL_SEQ_05_HTTP_として読めない応答は_agent_bad_response() -> None:
    """CALL-SEQ-05"""

    def garbage(request: httpx.Request) -> httpx.Response:
        raise httpx.RemoteProtocolError("bad", request=request)

    with pytest.raises(AgentBadResponseError):
        await make(Recorder(garbage)).call("take_screenshot", {})


@pytest.mark.parametrize("failure", ["unreachable", "bad", "problem"])
async def test_CALL_SEQ_失敗しても_qata_agent_へ要求を再送しない(failure: str) -> None:
    """CALL-SEQ-02 CALL-SEQ-03 CALL-SEQ-05（要求は一回だけ）"""

    def handler(request: httpx.Request) -> httpx.Response:
        if failure == "unreachable":
            raise httpx.ConnectError("x", request=request)
        return (
            httpx.Response(200, text="x")
            if failure == "bad"
            else problem(500, "screenshot_failed")
        )

    rec = Recorder(handler)
    with pytest.raises(Exception):  # noqa: B017, PT011  どの失敗でも、投げることだけを見る
        await make(rec).call("take_screenshot", {})
    assert len(rec.requests) == 1
