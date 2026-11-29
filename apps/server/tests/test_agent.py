"""qata-agent を呼ぶところ。qata-agent は偽物で置き換える。

図や表は docs/design/agent-client.md（AGT）。
場所の確かめは docs/design/startup.md（BOOT）。
"""

from __future__ import annotations

import json
import socket

import anyio
import httpx
import pytest

from qata_server import agent
from qata_server.agent import AgentClient, normalize_agent_url, redact_url
from qata_server.errors import Code, ToolFailure

from .conftest import fake_agent, png_bytes, png_response, problem, problem_response

pytestmark = pytest.mark.anyio

PLACE = "qata-agent（http://127.0.0.1:8000）"


async def failure(client: AgentClient) -> ToolFailure:
    with pytest.raises(ToolFailure) as info:
        await client.get_screenshot()
    return info.value


def answering(response: httpx.Response) -> AgentClient:
    return AgentClient(transport=fake_agent(lambda request: response))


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


# ---- AGT-COMB：応答の見分け ----


async def test_png_with_media_type_parameters_is_accepted():
    """AGT-COMB-01：content-type に引数が付いていても PNG として受ける。"""
    response = httpx.Response(
        200, content=png_bytes(), headers={"content-type": "image/png; q=1"}
    )
    assert await answering(response).get_screenshot() == png_bytes()


@pytest.mark.parametrize(
    ("response", "media_type"),
    [
        pytest.param(
            httpx.Response(
                200, content=b"not a png", headers={"content-type": "image/png"}
            ),
            "image/png",
            id="AGT-COMB-02",
        ),
        pytest.param(
            httpx.Response(
                200, content=png_bytes(), headers={"content-type": "text/plain"}
            ),
            "text/plain",
            id="AGT-COMB-03",
        ),
        pytest.param(
            httpx.Response(200, content=png_bytes()), "なし", id="AGT-COMB-04"
        ),
    ],
)
async def test_success_that_is_not_png_is_agent_error(
    response: httpx.Response, media_type: str
):
    """AGT-COMB-02、AGT-COMB-03、AGT-COMB-04：200 でも PNG でなければ agent_error。"""
    exc = await failure(answering(response))
    assert exc.code == Code.AGENT_ERROR
    assert exc.message == (
        f"{PLACE}の応答が PNG でない（HTTP 200、content-type {media_type}）"
    )


@pytest.mark.parametrize("media_type", ["IMAGE/PNG", "Image/Png; q=1"])
async def test_upper_case_media_type_is_png(media_type: str):
    """AGT-COMB-05：型の名前は、大文字・小文字を区別せずに比べる。"""
    response = httpx.Response(
        200, content=png_bytes(), headers={"content-type": media_type}
    )
    assert await answering(response).get_screenshot() == png_bytes()


async def test_asks_for_uncompressed_response():
    """AGT-RANGE-01、AGT-SEQ-01：圧縮を受けないことを、Accept-Encoding で知らせる。"""
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers["accept-encoding"])
        return png_response()

    await AgentClient(transport=fake_agent(handler)).get_screenshot()
    assert seen == ["identity"]


class Untouchable(httpx.AsyncByteStream):
    """読まれたら落ちる本文。"""

    async def __aiter__(self):  # type: ignore[override]
        raise AssertionError("本文を読んだ")
        yield b""


@pytest.mark.parametrize(
    ("status", "encoding"),
    [
        pytest.param(200, "gzip", id="AGT-COMB-18-gzip"),
        pytest.param(200, "deflate", id="AGT-COMB-18-deflate"),
        pytest.param(200, "GZIP", id="AGT-COMB-18-upper"),
        pytest.param(503, "gzip", id="AGT-COMB-18-error"),
        pytest.param(200, "br", id="AGT-CAUSE-10"),
    ],
)
async def test_compressed_response_is_refused(status: int, encoding: str):
    """AGT-COMB-18、AGT-CAUSE-10：圧縮した応答は、読まず、展開せずに agent_error。"""
    response = httpx.Response(
        status,
        headers={"content-type": "image/png", "content-encoding": encoding},
        stream=Untouchable(),
    )
    exc = await failure(answering(response))
    assert exc.code == Code.AGENT_ERROR
    assert (
        exc.message == f"{PLACE}の応答が圧縮されている（Content-Encoding {encoding}）"
    )


async def test_long_content_encoding_is_cut():
    """AGT-COMB-18：Content-Encoding の値は、先頭の 40 文字までを書く。"""
    value = "x" * 40 + "y" * 1000
    response = httpx.Response(
        200, headers={"content-encoding": value}, stream=Untouchable()
    )
    exc = await failure(answering(response))
    assert exc.message == (
        f"{PLACE}の応答が圧縮されている（Content-Encoding {'x' * 40}…）"
    )


@pytest.mark.parametrize("encoding", ["identity", "IDENTITY", ""])
async def test_identity_encoding_is_accepted(encoding: str):
    """AGT-COMB-18、AGT-COMB-01：identity（圧縮なし）は受ける。"""
    response = httpx.Response(
        200,
        content=png_bytes(),
        headers={"content-type": "image/png", "content-encoding": encoding},
    )
    assert await answering(response).get_screenshot() == png_bytes()


class Chunks(httpx.AsyncByteStream):
    """長さを知らせずに、少しずつ送る本文。"""

    def __init__(self, size: int, chunk: int = 1024, head: bytes = b"") -> None:
        self.size = size
        self.chunk = chunk
        self.head = head or png_bytes()[:8]
        self.sent = 0

    async def __aiter__(self):
        yield self.head
        while self.sent < self.size:
            self.sent += self.chunk
            yield b"\0" * self.chunk


async def test_png_over_limit_by_content_length():
    """AGT-COMB-06、AGT-CAUSE-08：Content-Length が上限を超えれば、読み始めない。"""
    stream = Chunks(size=10_000)

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={"content-type": "image/png", "content-length": "999999999"},
            stream=stream,
        )

    exc = await failure(AgentClient(max_png_bytes=4096, transport=fake_agent(handler)))
    assert exc.code == Code.AGENT_ERROR
    assert "大きすぎる" in exc.message
    assert stream.sent == 0


async def test_png_over_limit_is_agent_error_without_reading_it_all():
    """AGT-COMB-07、AGT-CAUSE-08：読むうちに上限を超えたら、そこでやめる。"""
    stream = Chunks(size=10_000_000)

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers={"content-type": "image/png"}, stream=stream)

    client = AgentClient(max_png_bytes=4096, transport=fake_agent(handler))
    exc = await failure(client)
    assert exc.code == Code.AGENT_ERROR
    assert "大きすぎる（HTTP 200" in exc.message
    assert stream.sent < 100_000


async def test_too_large_message_names_the_limit():
    """AGT-COMB-06、AGT-RANGE-01：説明に、上限の MB を書く。"""
    response = httpx.Response(
        200,
        headers={"content-type": "image/png", "content-length": str(65 * 1024 * 1024)},
        stream=Chunks(size=0),
    )
    exc = await failure(answering(response))
    assert exc.message == f"{PLACE}の応答が大きすぎる（HTTP 200、上限 64 MB）"


@pytest.mark.parametrize(
    ("status", "detail", "title", "message"),
    [
        pytest.param(
            503,
            "画面がロックされている",
            True,
            "画面がロックされている",
            id="AGT-COMB-08",
        ),
        pytest.param(
            500, "ログオフしている", True, "ログオフしている", id="AGT-COMB-08-500"
        ),
        pytest.param(503, None, True, "Screenshot failed", id="AGT-COMB-09"),
        pytest.param(
            503, None, False, "qata-agent が画面を撮れなかった", id="AGT-COMB-10"
        ),
    ],
)
async def test_screenshot_failed(
    status: int, detail: str | None, title: bool, message: str
):
    """AGT-COMB-08、AGT-COMB-09、AGT-COMB-10

    screenshot_failed は、detail、title、決まった文の順で説明にする。
    """
    body = problem("screenshot_failed", status, detail)
    if not title:
        del body["title"]
    exc = await failure(answering(httpx.Response(status, json=body)))
    assert exc.code == Code.SCREENSHOT_FAILED
    assert exc.message == message


@pytest.mark.parametrize(
    ("code", "status"),
    [
        pytest.param("client_not_allowed", 403, id="AGT-COMB-12-403"),
        pytest.param("not_found", 404, id="AGT-COMB-12-404"),
        pytest.param("method_not_allowed", 405, id="AGT-COMB-12-405"),
        pytest.param("internal_error", 500, id="AGT-COMB-12-500"),
    ],
)
async def test_other_agent_errors_are_agent_error(code: str, status: int):
    """AGT-COMB-12：qata-agent のほかのエラーは agent_error。HTTP と code を書く。"""
    body = problem(code, status)
    del body["title"]
    exc = await failure(answering(httpx.Response(status, json=body)))
    assert exc.code == Code.AGENT_ERROR
    assert exc.message == f"{PLACE}がエラーを返した（HTTP {status}、code {code}）"


@pytest.mark.parametrize(
    ("detail", "next_line"),
    [
        pytest.param("ない道", "ない道", id="AGT-COMB-11-detail"),
        pytest.param(None, "Not found", id="AGT-COMB-11-title"),
    ],
)
async def test_other_agent_error_keeps_detail_on_next_line(
    detail: str | None, next_line: str
):
    """AGT-COMB-11：detail があれば、なければ title を、次の行に書く。"""
    exc = await failure(answering(problem_response("not_found", 404, detail)))
    assert exc.code == Code.AGENT_ERROR
    assert exc.message == (
        f"{PLACE}がエラーを返した（HTTP 404、code not_found）\n{next_line}"
    )


@pytest.mark.parametrize(
    "response",
    [
        pytest.param(httpx.Response(502, text="Bad Gateway"), id="AGT-COMB-13-text"),
        pytest.param(
            httpx.Response(500, json=["not", "an", "object"]), id="AGT-COMB-13-array"
        ),
    ],
)
async def test_error_that_is_not_a_problem_is_agent_error(response: httpx.Response):
    """AGT-COMB-13：Problem として読めなければ、HTTP のステータスだけを書く。"""
    exc = await failure(answering(response))
    assert exc.code == Code.AGENT_ERROR
    assert exc.message == f"{PLACE}がエラーを返した（HTTP {response.status_code}）"


async def test_error_whose_code_is_not_text():
    """AGT-COMB-14：code が文字でなければ書かない。detail は次の行に書く。"""
    body = {
        "type": "about:blank",
        "title": "x",
        "status": 500,
        "code": 7,
        "detail": "d",
    }
    exc = await failure(answering(httpx.Response(500, json=body)))
    assert exc.code == Code.AGENT_ERROR
    assert exc.message == f"{PLACE}がエラーを返した（HTTP 500）\nd"


async def test_huge_error_body_is_not_read():
    """AGT-COMB-15、AGT-CAUSE-08：大きすぎるエラーの本文は読まない。"""
    exc = await failure(answering(httpx.Response(500, stream=Chunks(size=10_000_000))))
    assert exc.code == Code.AGENT_ERROR
    assert exc.message == f"{PLACE}がエラーを返した（HTTP 500）"


async def test_redirect_is_not_followed():
    """AGT-COMB-16：転送には付いていかない。"""
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return httpx.Response(302, headers={"location": "http://elsewhere.example/"})

    exc = await failure(AgentClient(transport=fake_agent(handler)))
    assert exc.code == Code.AGENT_ERROR
    assert exc.message == f"{PLACE}がエラーを返した（HTTP 302）"
    assert seen == ["http://127.0.0.1:8000/screenshot"]


@pytest.mark.parametrize(
    "response",
    [
        pytest.param(httpx.Response(204), id="AGT-COMB-17-204"),
        pytest.param(
            httpx.Response(
                201, content=png_bytes(), headers={"content-type": "image/png"}
            ),
            id="AGT-COMB-17-201",
        ),
        pytest.param(problem_response("screenshot_failed", 202, "x"), id="AGT-COMB-17"),
    ],
)
async def test_other_2xx_is_unexpected_response(response: httpx.Response):
    """AGT-COMB-17：200 以外の 2xx は、本文を見ずに agent_error。"""
    exc = await failure(answering(response))
    assert exc.code == Code.AGENT_ERROR
    assert exc.message == (
        f"{PLACE}が思っていない応答を返した（HTTP {response.status_code}）"
    )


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
    client.base_url = "http://user:secret@127.0.0.1:abc?token=secret"
    exc = await failure(client)
    assert exc.code == Code.AGENT_ERROR
    assert exc.message == (
        "qata-agent（http://***@127.0.0.1:abc）"
        "の場所を URL として使えない（InvalidURL）"
    )


async def test_other_exceptions_are_not_caught():
    """AGT-CAUSE-09：httpx のものでない例外は、受けずに投げる。"""

    def handler(request: httpx.Request) -> httpx.Response:
        raise RuntimeError("bug")

    with pytest.raises(RuntimeError):
        await AgentClient(transport=fake_agent(handler)).get_screenshot()


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


async def test_nothing_listening_is_agent_unreachable():
    """AGT-CAUSE-01：本物の通信で、待ち受けていないポートを呼ぶ。"""
    client = AgentClient(f"http://127.0.0.1:{free_port()}", timeout=10)
    exc = await failure(client)
    assert exc.code == Code.AGENT_UNREACHABLE


# ---- AGT-RANGE：上限の値 ----


def test_limits():
    """AGT-RANGE-01、AGT-RANGE-02、AGT-RANGE-03、AGT-RANGE-04：上限の値。"""
    assert agent.MAX_PNG_BYTES == 64 * 1024 * 1024
    assert agent.MAX_PROBLEM_BYTES == 64 * 1024
    assert agent.DEFAULT_TIMEOUT == 15
    assert agent.CONNECT_TIMEOUT == 5


def png_of_size(size: int) -> bytes:
    return png_bytes()[:8] + b"\0" * (size - 8)


@pytest.mark.parametrize(
    ("size", "ok"),
    [
        pytest.param(4096, True, id="AGT-RANGE-01-at"),
        pytest.param(4097, False, id="AGT-RANGE-01-over"),
    ],
)
async def test_png_size_boundary(size: int, ok: bool):
    """AGT-RANGE-01：上限ちょうどは受け、1 バイト超えると受けない。"""
    body = png_of_size(size)
    for length in (True, False):
        # Content-Length を付けたときも、付けずに流したときも同じ
        if length:
            response = httpx.Response(
                200, content=body, headers={"content-type": "image/png"}
            )
        else:
            response = httpx.Response(
                200,
                headers={"content-type": "image/png"},
                stream=Chunks(size=size - 8, chunk=1),
            )
        client = AgentClient(
            max_png_bytes=4096, transport=fake_agent(lambda request, r=response: r)
        )
        if ok:
            assert await client.get_screenshot() == body
        else:
            assert (await failure(client)).code == Code.AGENT_ERROR


def problem_of_size(size: int) -> bytes:
    body = problem("screenshot_failed", 503, "")
    base = len(json.dumps(body).encode())
    body["detail"] = "x" * (size - base)
    data = json.dumps(body).encode()
    assert len(data) == size
    return data


@pytest.mark.parametrize(
    ("size", "read"),
    [
        pytest.param(64 * 1024, True, id="AGT-RANGE-02-at"),
        pytest.param(64 * 1024 + 1, False, id="AGT-RANGE-02-over"),
    ],
)
async def test_problem_size_boundary(size: int, read: bool):
    """AGT-RANGE-02：エラーの本文は、上限ちょうどまで読む。"""
    response = httpx.Response(503, content=problem_of_size(size))
    exc = await failure(answering(response))
    if read:
        assert exc.code == Code.SCREENSHOT_FAILED
    else:
        assert exc.code == Code.AGENT_ERROR
        assert exc.message == f"{PLACE}がエラーを返した（HTTP 503）"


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


# ---- BOOT-RANGE：場所の確かめ ----


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        pytest.param(
            "http://127.0.0.1:8000", "http://127.0.0.1:8000", id="BOOT-RANGE-03"
        ),
        pytest.param(
            "HTTPS://agent.example", "HTTPS://agent.example", id="BOOT-RANGE-03-upper"
        ),
        pytest.param("http://[::1]:8000", "http://[::1]:8000", id="BOOT-RANGE-04-ipv6"),
        pytest.param("http://h:1", "http://h:1", id="BOOT-RANGE-05-low"),
        pytest.param("http://h:65535", "http://h:65535", id="BOOT-RANGE-05-high"),
        pytest.param("http://h:", "http://h:", id="BOOT-RANGE-05-empty"),
        pytest.param(
            "http://127.0.0.1:8000/", "http://127.0.0.1:8000", id="BOOT-RANGE-06"
        ),
        pytest.param(
            "https://agent.example/qata/",
            "https://agent.example/qata",
            id="BOOT-RANGE-06-path",
        ),
        pytest.param("  http://h:8000  ", "http://h:8000", id="BOOT-RANGE-09"),
    ],
)
def test_normalize_agent_url(url: str, expected: str):
    """BOOT-RANGE-03、BOOT-RANGE-04、BOOT-RANGE-05、BOOT-RANGE-06、BOOT-RANGE-09：受け付ける場所と、整えたあとの形。"""
    assert normalize_agent_url(url) == expected


@pytest.mark.parametrize(
    "url",
    [
        pytest.param("", id="BOOT-RANGE-03-empty"),
        pytest.param("127.0.0.1:8000", id="BOOT-RANGE-03-no-scheme"),
        pytest.param("ftp://127.0.0.1", id="BOOT-RANGE-03-ftp"),
        pytest.param("http://", id="BOOT-RANGE-04"),
        pytest.param("http://127.0.0.1:abc", id="BOOT-RANGE-05-abc"),
        pytest.param("http://127.0.0.1:0", id="BOOT-RANGE-05-0"),
        pytest.param("http://127.0.0.1:99999", id="BOOT-RANGE-05-99999"),
        pytest.param("http://[::1", id="BOOT-RANGE-04-broken"),
        pytest.param("http://h/?a=1", id="BOOT-RANGE-08-query"),
        pytest.param("http://h/#x", id="BOOT-RANGE-08-fragment"),
        pytest.param("http://a b/", id="BOOT-RANGE-09"),
    ],
)
def test_normalize_agent_url_rejects(url: str):
    """BOOT-RANGE-03、BOOT-RANGE-04、BOOT-RANGE-05、BOOT-RANGE-08、BOOT-RANGE-09：受け付けない場所。"""
    with pytest.raises(ValueError):
        normalize_agent_url(url)


@pytest.mark.parametrize(
    "url",
    [
        pytest.param("http://user:secret@127.0.0.1:8000", id="BOOT-RANGE-07"),
        pytest.param("http://user@127.0.0.1:8000", id="BOOT-RANGE-07-user"),
    ],
)
def test_normalize_agent_url_rejects_credentials_without_echoing(url: str):
    """BOOT-RANGE-07、BOOT-CAUSE-05：ユーザー名・パスワードは、文に出さずに断る。"""
    with pytest.raises(ValueError) as info:
        normalize_agent_url(url)
    assert "secret" not in str(info.value)
    assert "user" not in str(info.value)
    assert "http://***@127.0.0.1:8000" in str(info.value)


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        pytest.param(
            "http://user:secret@127.0.0.1:abc",
            "http://***@127.0.0.1:abc",
            id="BOOT-MASK-01",
        ),
        pytest.param(
            "http://user@127.0.0.1:8000", "http://***@127.0.0.1:8000", id="BOOT-MASK-02"
        ),
        pytest.param(
            "http://127.0.0.1:8000/?token=secret",
            "http://127.0.0.1:8000/",
            id="BOOT-MASK-03",
        ),
        pytest.param(
            "http://127.0.0.1:8000/#secret", "http://127.0.0.1:8000/", id="BOOT-MASK-04"
        ),
        pytest.param("http://u:p@ss@h:8000", "http://***@h:8000", id="BOOT-MASK-05"),
        pytest.param("user:secret@h:8000", "***@h:8000", id="BOOT-MASK-06"),
        pytest.param("http://h/a@b", "http://***@b", id="BOOT-MASK-07"),
        pytest.param("http://u:p@h/?q=a@b", "http://***@b", id="BOOT-MASK-08"),
        pytest.param(
            "http://127.0.0.1:8000", "http://127.0.0.1:8000", id="BOOT-MASK-09"
        ),
        pytest.param("http://[::1", "http://[::1", id="BOOT-MASK-10"),
        pytest.param(
            "http://user:pa#ss@127.0.0.1:8000",
            "http://***@127.0.0.1:8000",
            id="BOOT-MASK-11",
        ),
        pytest.param(
            "http://user:pa?ss@127.0.0.1:8000",
            "http://***@127.0.0.1:8000",
            id="BOOT-MASK-12",
        ),
        pytest.param("u:pw@h:8000/a://b@c", "***@c", id="BOOT-MASK-13"),
        pytest.param(
            "http://us/er:p://w@h:8000", "http://***@h:8000", id="BOOT-MASK-14"
        ),
        pytest.param("user:pw@h/x://y", "***@h/x://y", id="BOOT-MASK-15"),
        pytest.param("http://h:8000/?token=a#b", "http://h:8000/", id="BOOT-MASK-16"),
    ],
)
def test_redact_url(url: str, expected: str):
    """BOOT-MASK（番号はパラメータの id）：URL の伏せ方。"""
    assert redact_url(url) == expected


@pytest.mark.parametrize(
    "url",
    [
        pytest.param("ftp://user:secret@127.0.0.1", id="BOOT-RANGE-03-secret"),
        pytest.param("http://user:secret@", id="BOOT-RANGE-04-secret"),
        pytest.param("http://user:secret@[::1", id="BOOT-RANGE-04-broken-secret"),
        pytest.param("http://user:secret@127.0.0.1:abc", id="BOOT-RANGE-05-secret"),
        pytest.param("http://user:secret@127.0.0.1:0", id="BOOT-RANGE-05-range-secret"),
        pytest.param("http://h/?token=secret", id="BOOT-RANGE-08-secret"),
        pytest.param("http://h/#secret", id="BOOT-RANGE-08-fragment-secret"),
        pytest.param("http://user:secret@a b/", id="BOOT-RANGE-09-secret"),
        pytest.param("http://user:pa#ss@127.0.0.1:8000", id="BOOT-MASK-11-reject"),
        pytest.param("http://user:pa?ss@127.0.0.1:8000", id="BOOT-MASK-12-reject"),
        pytest.param("user:pw@h:8000/a://b@c", id="BOOT-MASK-13-reject"),
        pytest.param("http://us/er:pa://ss@h:8000", id="BOOT-MASK-14-reject"),
        pytest.param("user:pw@h/x://y", id="BOOT-MASK-15-reject"),
    ],
)
def test_normalize_agent_url_never_echoes_secrets(url: str):
    """BOOT-RANGE-04、BOOT-RANGE-08、BOOT-CAUSE-06：どの誤りの文にも、秘密を出さない。"""
    with pytest.raises(ValueError) as info:
        normalize_agent_url(url)
    message = str(info.value)
    for secret in ("secret", "user", "pa", "ss", "pw"):
        assert secret not in message


@pytest.mark.parametrize(
    "url",
    [
        pytest.param("http://user:pa#ss@127.0.0.1:8000", id="BOOT-CAUSE-05-hash"),
        pytest.param("http://user:pa?ss@127.0.0.1:8000", id="BOOT-CAUSE-05-query"),
        pytest.param("user:pw@h/x://y", id="BOOT-CAUSE-05-no-scheme"),
        pytest.param("http://h/a@b", id="BOOT-RANGE-06-at"),
        pytest.param("http://user:secret@127.0.0.1:abc", id="BOOT-CAUSE-05"),
    ],
)
def test_any_at_sign_is_rejected_as_credentials(url: str):
    """BOOT-CAUSE-05、BOOT-RANGE-06、BOOT-RANGE-07：@ があれば、ほかの誤りより先に断る。

    何が誤りか（ユーザー名やパスワードを付けた）が分かる文にする。
    """
    with pytest.raises(ValueError) as info:
        normalize_agent_url(url)
    message = str(info.value)
    assert message.startswith(
        "qata-agent の場所に、ユーザー名やパスワード（…@）は付けない"
    )
    assert "***@" in message
