"""qata-agent の POST /tap を呼ぶところ。qata-agent はモックで置き換える。

図や表は docs/design/agent-client.md の「タップする応答の見分け」
（AGT-SEQ-05・AGT-TAP・AGT-RANGE-06）と、docs/design/logging.md の LOG-EVENT-08。
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator, Callable

import httpx
import pytest

from qata_server.agent import AgentClient
from qata_server.agent.tap import MAX_TAP_BYTES
from qata_server.errors import Code, QataError

from ..conftest import fake_agent, problem, problem_response, tap_response
from .conftest import PLACE, answering

pytestmark = pytest.mark.anyio

X, Y = 120, 45


async def tap_failure(client: AgentClient) -> QataError:
    with pytest.raises(QataError) as info:
        await client.tap(X, Y)
    return info.value


def json_response(
    body: bytes, content_type: str = "application/json"
) -> httpx.Response:
    return httpx.Response(200, content=body, headers={"content-type": content_type})


async def test_posts_the_position_and_accepts_the_echo():
    """AGT-SEQ-05、AGT-TAP-01

    POST /tap に x・y を送り、同じ位置が返ればタップできた。
    """
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return tap_response(X, Y)

    await AgentClient(transport=fake_agent(handler)).tap(X, Y)
    [request] = seen
    assert request.method == "POST"
    assert str(request.url) == "http://127.0.0.1:8000/tap"
    assert json.loads(request.content) == {"x": X, "y": Y}
    assert request.headers["content-type"] == "application/json"
    assert request.headers["accept"] == "application/json"
    assert request.headers["accept-encoding"] == "identity"


@pytest.mark.parametrize(
    "content_type",
    [
        pytest.param("application/json; charset=utf-8", id="AGT-TAP-01-params"),
        pytest.param("APPLICATION/JSON", id="AGT-TAP-01-case"),
    ],
)
async def test_json_type_is_matched_loosely(content_type: str):
    """AGT-TAP-01：型の名前は大文字・小文字を区別せず、引数が付いてもよい。"""
    body = b'{"x": 120, "y": 45}'
    await answering(json_response(body, content_type)).tap(X, Y)


@pytest.mark.parametrize(
    ("content_type", "shown"),
    [
        pytest.param("text/plain", "text/plain", id="AGT-TAP-02"),
        pytest.param("", "なし", id="AGT-TAP-02-none"),
    ],
)
async def test_not_json_is_agent_error(content_type: str, shown: str):
    """AGT-TAP-02：200 だが JSON の型でなければ agent_error。"""
    response = httpx.Response(200, content=b'{"x": 120, "y": 45}')
    if content_type:
        response.headers["content-type"] = content_type
    exc = await tap_failure(answering(response))
    assert exc.code == Code.AGENT_ERROR
    assert exc.message == (
        f"{PLACE}の応答が契約の形でない（HTTP 200、content-type {shown}）"
    )


@pytest.mark.parametrize(
    "body",
    [
        pytest.param(b"{not json", id="AGT-TAP-03-not-json"),
        pytest.param(b"[120, 45]", id="AGT-TAP-03-not-object"),
        pytest.param(b'{"x": 120}', id="AGT-TAP-03-no-y"),
        pytest.param(b'{"y": 45}', id="AGT-TAP-03-no-x"),
        pytest.param(b'{"x": "120", "y": 45}', id="AGT-TAP-03-text"),
        pytest.param(b'{"x": 120.0, "y": 45}', id="AGT-TAP-03-float"),
        pytest.param(b'{"x": true, "y": 45}', id="AGT-TAP-03-bool"),
        pytest.param(b'{"x": 120, "y": 45, "z": 1}', id="AGT-TAP-03-extra"),
    ],
)
async def test_body_out_of_contract_is_agent_error(body: bytes):
    """AGT-TAP-03：本文が契約の形でなければ agent_error。"""
    exc = await tap_failure(answering(json_response(body)))
    assert exc.code == Code.AGENT_ERROR
    assert exc.message == f"{PLACE}の応答が契約の形でない（HTTP 200）"


@pytest.mark.parametrize(
    ("x", "y"),
    [
        pytest.param(121, 45, id="AGT-TAP-04-x"),
        pytest.param(120, 9999, id="AGT-TAP-04-y"),
        pytest.param(45, 120, id="AGT-TAP-04-swapped"),
    ],
)
async def test_other_position_is_agent_error_without_its_value(x: int, y: int):
    """AGT-TAP-04：違う位置が返れば agent_error。相手の値は載せない。"""
    exc = await tap_failure(answering(tap_response(x, y)))
    assert exc.code == Code.AGENT_ERROR
    assert exc.message == (
        f"{PLACE}が、送った位置（(120, 45)）と違う位置をタップしたと返した"
    )
    assert "9999" not in exc.message


@pytest.mark.parametrize(
    ("size", "ok"),
    [
        pytest.param(MAX_TAP_BYTES, True, id="AGT-RANGE-06-limit"),
        pytest.param(MAX_TAP_BYTES + 1, False, id="AGT-TAP-05"),
    ],
)
async def test_body_limit(size: int, ok: bool):
    """AGT-RANGE-06、AGT-TAP-05：64 KB ちょうどまで読み、超えたら agent_error。"""
    head = b'{"x": 120, "y": 45}'
    body = head + b" " * (size - len(head))
    client = answering(json_response(body))
    if ok:
        await client.tap(X, Y)
        return
    exc = await tap_failure(client)
    assert exc.code == Code.AGENT_ERROR
    assert exc.message == f"{PLACE}の応答が大きすぎる（HTTP 200、上限 64 KB）"


async def test_body_over_limit_stops_reading():
    """AGT-TAP-05：Content-Length がなくても、読むうちに超えたらそこでやめる。"""
    sent = 0

    async def chunks() -> AsyncIterator[bytes]:
        nonlocal sent
        for _ in range(1000):
            sent += 1
            yield b" " * 1024

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, content=chunks(), headers={"content-type": "application/json"}
        )

    exc = await tap_failure(AgentClient(transport=fake_agent(handler)))
    assert exc.code == Code.AGENT_ERROR
    assert sent < 1000


OUT = "position_out_of_screen"
RANGE = "受け付ける範囲は 0 ≤ x < 1920、0 ≤ y < 1080"


@pytest.mark.parametrize(
    ("code", "status", "detail", "title", "message"),
    [
        pytest.param(
            "input_failed",
            503,
            "画面がロックされている",
            True,
            "画面がロックされている",
            id="AGT-TAP-06",
        ),
        pytest.param("input_failed", 503, None, True, "Input failed", id="AGT-TAP-07"),
        pytest.param(
            "input_failed",
            503,
            None,
            False,
            "qata-agent がタップできなかった",
            id="AGT-TAP-08",
        ),
        pytest.param(OUT, 400, RANGE, True, RANGE, id="AGT-TAP-09"),
        pytest.param(OUT, 400, None, True, "Position out of screen", id="AGT-TAP-10"),
        pytest.param(OUT, 400, None, False, "位置が画面の外", id="AGT-TAP-11"),
    ],
)
async def test_passed_through_errors(
    code: str, status: int, detail: str | None, title: bool, message: str
):
    """AGT-TAP-06、AGT-TAP-07、AGT-TAP-08、AGT-TAP-09、AGT-TAP-10、AGT-TAP-11

    input_failed と position_out_of_screen は、その code のまま、detail、title、
    決まった文の順で説明にする。
    """
    body = problem(code, status, detail)
    if not title:
        del body["title"]
    exc = await tap_failure(answering(httpx.Response(status, json=body)))
    assert exc.code == code
    assert exc.message == message


@pytest.mark.parametrize(
    ("code", "status"),
    [
        pytest.param("invalid_request", 400, id="AGT-TAP-12-invalid-request"),
        pytest.param("screenshot_failed", 503, id="AGT-TAP-12-screenshot"),
        pytest.param("not_found", 404, id="AGT-TAP-12-not-found"),
    ],
)
async def test_other_errors_are_agent_error(code: str, status: int):
    """AGT-TAP-12：通すもののほかのエラーは agent_error。detail は次の行に。"""
    exc = await tap_failure(answering(problem_response(code, status, "説明")))
    assert exc.code == Code.AGENT_ERROR
    assert exc.message == (
        f"{PLACE}がエラーを返した（HTTP {status}、code {code}）\n説明"
    )


Make = Callable[[], httpx.Response]


@pytest.mark.parametrize(
    ("make", "message"),
    [
        pytest.param(
            lambda: httpx.Response(400, content=b"bad"),
            "がエラーを返した（HTTP 400）",
            id="AGT-TAP-13-not-problem",
        ),
        pytest.param(
            lambda: httpx.Response(302, headers={"location": "http://x/"}),
            "がエラーを返した（HTTP 302）",
            id="AGT-TAP-13-redirect",
        ),
        pytest.param(
            lambda: httpx.Response(204),
            "が思っていない応答を返した（HTTP 204）",
            id="AGT-TAP-13-other-2xx",
        ),
        pytest.param(
            lambda: httpx.Response(
                200, content=b"x", headers={"content-encoding": "gzip"}
            ),
            "の応答が圧縮されている（Content-Encoding gzip）",
            id="AGT-TAP-13-compressed",
        ),
        pytest.param(
            lambda: httpx.Response(400, json=problem(OUT, 400, "x" * MAX_TAP_BYTES)),
            "がエラーを返した（HTTP 400）",
            id="AGT-TAP-13-huge-problem",
        ),
    ],
)
async def test_unreadable_answers_are_agent_error(make: Make, message: str):
    """AGT-TAP-13

    本文を読まない・Problem でない応答は、position_out_of_screen でも agent_error。
    """
    exc = await tap_failure(answering(make()))
    assert exc.code == Code.AGENT_ERROR
    assert exc.message == f"{PLACE}{message}"


async def test_unreachable_agent_is_agent_unreachable():
    """AGT-SEQ-05、AGT-CAUSE-01：つなぐときの失敗は、撮るときと同じ扱い。"""

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    exc = await tap_failure(AgentClient(transport=fake_agent(handler)))
    assert exc.code == Code.AGENT_UNREACHABLE
    assert exc.message == f"{PLACE}につながらない"


async def test_position_is_logged_at_debug(log_lines: Callable[[], list[str]]):
    """LOG-EVENT-08：タップさせる位置を debug で出す。場所の URL は出さない。"""
    await answering(tap_response(X, Y)).tap(X, Y)
    lines = log_lines()
    assert any(
        "DEBUG qata-server qata_server.agent.client"
        " qata-agent にタップさせる：(120, 45)" in line
        for line in lines
    )
    assert not [line for line in lines if "127.0.0.1:8000" in line]
