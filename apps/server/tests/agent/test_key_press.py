"""qata-agent の POST /key-press を呼ぶところ。qata-agent はモックで置き換える。

図や表は docs/design/agent-client.md の「キーを押す応答の見分け」
（AGT-SEQ-04・AGT-PRESS・AGT-RANGE-05）と、docs/design/logging.md の LOG-EVENT-07。
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator, Callable

import httpx
import pytest

from qata_server.agent import AgentClient
from qata_server.agent.key_press import MAX_KEY_PRESS_BYTES
from qata_server.errors import Code, QataError

from ..conftest import fake_agent, key_press_response, problem, problem_response
from .conftest import PLACE

pytestmark = pytest.mark.anyio

KEY = "KeyA"


def answering(response: httpx.Response) -> AgentClient:
    return AgentClient(transport=fake_agent(lambda request: response))


async def press_failure(client: AgentClient, key: str = KEY) -> QataError:
    with pytest.raises(QataError) as info:
        await client.press_key(key)
    return info.value


def json_response(
    body: bytes, content_type: str = "application/json"
) -> httpx.Response:
    return httpx.Response(200, content=body, headers={"content-type": content_type})


async def test_posts_the_key_and_accepts_the_echo():
    """AGT-SEQ-04、AGT-PRESS-01

    POST /key-press に key を送り、同じ key が返れば押せた。
    """
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return key_press_response(KEY)

    await AgentClient(transport=fake_agent(handler)).press_key(KEY)
    [request] = seen
    assert request.method == "POST"
    assert str(request.url) == "http://127.0.0.1:8000/key-press"
    assert json.loads(request.content) == {"key": KEY}
    assert request.headers["content-type"] == "application/json"
    assert request.headers["accept"] == "application/json"
    assert request.headers["accept-encoding"] == "identity"


@pytest.mark.parametrize(
    "content_type",
    [
        pytest.param("application/json; charset=utf-8", id="AGT-PRESS-01-params"),
        pytest.param("APPLICATION/JSON", id="AGT-PRESS-01-case"),
    ],
)
async def test_json_type_is_matched_loosely(content_type: str):
    """AGT-PRESS-01：型の名前は大文字・小文字を区別せず、引数が付いてもよい。"""
    await answering(json_response(b'{"key": "KeyA"}', content_type)).press_key(KEY)


@pytest.mark.parametrize(
    ("content_type", "shown"),
    [
        pytest.param("text/plain", "text/plain", id="AGT-PRESS-02"),
        pytest.param("", "なし", id="AGT-PRESS-02-none"),
    ],
)
async def test_not_json_is_agent_error(content_type: str, shown: str):
    """AGT-PRESS-02：200 だが JSON の型でなければ agent_error。"""
    response = httpx.Response(200, content=b'{"key": "KeyA"}')
    if content_type:
        response.headers["content-type"] = content_type
    exc = await press_failure(answering(response))
    assert exc.code == Code.AGENT_ERROR
    assert exc.message == (
        f"{PLACE}の応答が契約の形でない（HTTP 200、content-type {shown}）"
    )


@pytest.mark.parametrize(
    "body",
    [
        pytest.param(b"{not json", id="AGT-PRESS-03-not-json"),
        pytest.param(b"\xff\xfe", id="AGT-PRESS-03-not-utf8"),
        pytest.param(b'["KeyA"]', id="AGT-PRESS-03-not-object"),
        pytest.param(b"{}", id="AGT-PRESS-03-no-key"),
        pytest.param(b'{"key": 1}', id="AGT-PRESS-03-not-text"),
        pytest.param(b'{"key": "KeyA", "x": 1}', id="AGT-PRESS-03-extra"),
    ],
)
async def test_body_out_of_contract_is_agent_error(body: bytes):
    """AGT-PRESS-03：本文が契約の形でなければ agent_error。"""
    exc = await press_failure(answering(json_response(body)))
    assert exc.code == Code.AGENT_ERROR
    assert exc.message == f"{PLACE}の応答が契約の形でない（HTTP 200）"


async def test_other_key_is_agent_error_without_its_value():
    """AGT-PRESS-04：違うキーが返れば agent_error。相手の値は載せない。"""
    exc = await press_failure(answering(key_press_response("secret-like-value")))
    assert exc.code == Code.AGENT_ERROR
    assert exc.message == f"{PLACE}が、送ったキー（KeyA）と違うキーを押したと返した"
    assert "secret-like-value" not in exc.message


@pytest.mark.parametrize(
    ("size", "ok"),
    [
        pytest.param(MAX_KEY_PRESS_BYTES, True, id="AGT-RANGE-05-limit"),
        pytest.param(MAX_KEY_PRESS_BYTES + 1, False, id="AGT-PRESS-05"),
    ],
)
async def test_body_limit(size: int, ok: bool):
    """AGT-RANGE-05、AGT-PRESS-05：64 KB ちょうどまで読み、超えたら agent_error。"""
    head = b'{"key": "KeyA"}'
    body = head + b" " * (size - len(head))
    client = answering(json_response(body))
    if ok:
        await client.press_key(KEY)
        return
    exc = await press_failure(client)
    assert exc.code == Code.AGENT_ERROR
    assert exc.message == f"{PLACE}の応答が大きすぎる（HTTP 200、上限 64 KB）"


async def test_body_over_limit_stops_reading():
    """AGT-PRESS-05：Content-Length がなくても、読むうちに超えたらそこでやめる。"""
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

    exc = await press_failure(AgentClient(transport=fake_agent(handler)))
    assert exc.code == Code.AGENT_ERROR
    assert sent < 1000


@pytest.mark.parametrize(
    ("detail", "title", "message"),
    [
        pytest.param(
            "画面がロックされている", True, "画面がロックされている", id="AGT-PRESS-06"
        ),
        pytest.param(None, True, "Input failed", id="AGT-PRESS-07"),
        pytest.param(None, False, "qata-agent がキーを押せなかった", id="AGT-PRESS-08"),
    ],
)
async def test_input_failed(detail: str | None, title: bool, message: str):
    """AGT-PRESS-06、AGT-PRESS-07、AGT-PRESS-08

    input_failed は、detail、title、決まった文の順で説明にする。
    """
    body = problem("input_failed", 503, detail)
    if not title:
        del body["title"]
    exc = await press_failure(answering(httpx.Response(503, json=body)))
    assert exc.code == Code.INPUT_FAILED
    assert exc.message == message


@pytest.mark.parametrize(
    ("code", "status"),
    [
        pytest.param("invalid_request", 400, id="AGT-PRESS-09-invalid-request"),
        pytest.param("screenshot_failed", 503, id="AGT-PRESS-09-screenshot"),
        pytest.param("not_found", 404, id="AGT-PRESS-09-not-found"),
    ],
)
async def test_other_errors_are_agent_error(code: str, status: int):
    """AGT-PRESS-09：input_failed のほかのエラーは agent_error。detail は次の行に。"""
    exc = await press_failure(answering(problem_response(code, status, "説明")))
    assert exc.code == Code.AGENT_ERROR
    assert exc.message == (
        f"{PLACE}がエラーを返した（HTTP {status}、code {code}）\n説明"
    )


Make = Callable[[], httpx.Response]


@pytest.mark.parametrize(
    ("make", "message"),
    [
        pytest.param(
            lambda: httpx.Response(503, content=b"busy"),
            "がエラーを返した（HTTP 503）",
            id="AGT-PRESS-10-not-problem",
        ),
        pytest.param(
            lambda: httpx.Response(302, headers={"location": "http://x/"}),
            "がエラーを返した（HTTP 302）",
            id="AGT-PRESS-10-redirect",
        ),
        pytest.param(
            lambda: httpx.Response(204),
            "が思っていない応答を返した（HTTP 204）",
            id="AGT-PRESS-10-other-2xx",
        ),
        pytest.param(
            lambda: httpx.Response(
                200, content=b"x", headers={"content-encoding": "gzip"}
            ),
            "の応答が圧縮されている（Content-Encoding gzip）",
            id="AGT-PRESS-10-compressed",
        ),
        pytest.param(
            lambda: httpx.Response(
                503,
                json=problem("input_failed", 503, "x" * MAX_KEY_PRESS_BYTES),
            ),
            "がエラーを返した（HTTP 503）",
            id="AGT-PRESS-10-huge-problem",
        ),
    ],
)
async def test_unreadable_answers_are_agent_error(make: Make, message: str):
    """AGT-PRESS-10

    本文を読まない・Problem でない応答は、input_failed でも agent_error。
    """
    exc = await press_failure(answering(make()))
    assert exc.code == Code.AGENT_ERROR
    assert exc.message == f"{PLACE}{message}"


async def test_unreachable_agent_is_agent_unreachable():
    """AGT-SEQ-04、AGT-CAUSE-01：つなぐときの失敗は、撮るときと同じ扱い。"""

    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    exc = await press_failure(AgentClient(transport=fake_agent(handler)))
    assert exc.code == Code.AGENT_UNREACHABLE
    assert exc.message == f"{PLACE}につながらない"


async def test_key_is_logged_at_debug(log_lines: Callable[[], list[str]]):
    """LOG-EVENT-07：押させるキーの名前を debug で出す。場所の URL は出さない。"""
    await answering(key_press_response(KEY)).press_key(KEY)
    lines = log_lines()
    assert any(
        "DEBUG qata-server qata_server.agent.client qata-agent にキーを押させる：KeyA"
        in line
        for line in lines
    )
    assert not [line for line in lines if "127.0.0.1:8000" in line]
