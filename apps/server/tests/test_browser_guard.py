"""ブラウザからの呼び出しの確かめ（Host・Origin・Sec-Fetch-Site）。

図や表は docs/design/browser-guard.md（GUARD）。
"""

from __future__ import annotations

from collections.abc import MutableMapping
from pathlib import Path
from typing import Any

import httpx
import pytest
from jsonschema.protocols import Validator
from starlette.datastructures import Headers
from starlette.types import Receive, Scope, Send

from qata_server.browser_guard import BrowserGuard, check_request

from .procedures.fakes import FakeAgent
from .rest.helpers import SHOT, build, client, save

PORT = 8100
GOOD_HOST = ("host", "127.0.0.1:8100")
API = "/api/procedures"
HOST = "host_not_allowed"
ORIGIN = "origin_not_allowed"


def headers(*pairs: tuple[str, str]) -> Headers:
    return Headers(raw=[(name.encode(), value.encode()) for name, value in pairs])


def checked(path: str, *pairs: tuple[str, str]) -> str | None:
    found = check_request(path, headers(*pairs), PORT)
    return None if found is None else str(found)


# ---- GUARD-HOST ----


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        pytest.param(["127.0.0.1:8100"], None, id="GUARD-HOST-01"),
        pytest.param(["localhost:8100"], None, id="GUARD-HOST-01-localhost"),
        pytest.param(["[::1]:8100"], None, id="GUARD-HOST-01-v6"),
        pytest.param(["127.0.0.1:9999"], HOST, id="GUARD-HOST-02"),
        pytest.param(["127.0.0.1"], HOST, id="GUARD-HOST-03"),
        pytest.param(["localhost"], HOST, id="GUARD-HOST-03-localhost"),
        pytest.param(["evil.example:8100"], HOST, id="GUARD-HOST-04"),
        pytest.param(["localhost.:8100"], HOST, id="GUARD-HOST-04-dot"),
        pytest.param(["LOCALHOST:8100"], HOST, id="GUARD-HOST-05"),
        pytest.param([], HOST, id="GUARD-HOST-06"),
        pytest.param([""], HOST, id="GUARD-HOST-06-empty"),
        pytest.param(["127.0.0.1:8100", "127.0.0.1:8100"], HOST, id="GUARD-HOST-07"),
    ],
)
def test_host(values: list[str], expected: str | None):
    """Host の受け付け方（番号は id）。"""
    assert checked("/", *[("host", value) for value in values]) == expected


# ---- GUARD-ORIGIN・GUARD-FETCH ----


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        pytest.param(["http://127.0.0.1:8100"], None, id="GUARD-ORIGIN-01"),
        pytest.param(["http://localhost:8100"], None, id="GUARD-ORIGIN-01-localhost"),
        pytest.param(["http://[::1]:8100"], None, id="GUARD-ORIGIN-01-v6"),
        pytest.param(["http://evil.example"], ORIGIN, id="GUARD-ORIGIN-02"),
        pytest.param(["http://localhost:3000"], ORIGIN, id="GUARD-ORIGIN-03"),
        pytest.param(["http://127.0.0.1"], ORIGIN, id="GUARD-ORIGIN-03-no-port"),
        pytest.param(["null"], ORIGIN, id="GUARD-ORIGIN-04"),
        pytest.param(["https://127.0.0.1:8100"], ORIGIN, id="GUARD-ORIGIN-05"),
        pytest.param([""], ORIGIN, id="GUARD-ORIGIN-06"),
        pytest.param(["http://127.0.0.1:8100/"], ORIGIN, id="GUARD-ORIGIN-06-slash"),
        pytest.param(["http://127.0.0.1:8100", "null"], ORIGIN, id="GUARD-ORIGIN-07"),
    ],
)
def test_origin(values: list[str], expected: str | None):
    """Origin の受け付け方（番号は id）。"""
    pairs = [("origin", value) for value in values]
    assert checked(API, GOOD_HOST, *pairs) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        pytest.param("same-origin", None, id="GUARD-FETCH-01"),
        pytest.param("none", None, id="GUARD-FETCH-01-none"),
        pytest.param("cross-site", ORIGIN, id="GUARD-FETCH-02"),
        pytest.param("same-site", ORIGIN, id="GUARD-FETCH-02-same-site"),
        pytest.param("other", ORIGIN, id="GUARD-FETCH-03"),
        pytest.param("", ORIGIN, id="GUARD-FETCH-03-empty"),
    ],
)
def test_fetch_site(value: str, expected: str | None):
    """Sec-Fetch-Site の受け付け方（番号は id）。"""
    assert checked(API, GOOD_HOST, ("sec-fetch-site", value)) == expected


# ---- GUARD-COMB ----

BAD_HOST = ("host", "evil.example:8100")
OK_ORIGIN = ("origin", "http://localhost:8100")
BAD_ORIGIN = ("origin", "http://evil.example")
OK_SITE = ("sec-fetch-site", "same-origin")
BAD_SITE = ("sec-fetch-site", "cross-site")


@pytest.mark.parametrize(
    ("path", "pairs", "expected"),
    [
        pytest.param("/", [BAD_HOST], HOST, id="GUARD-COMB-02"),
        pytest.param(API, [BAD_HOST, OK_ORIGIN], HOST, id="GUARD-COMB-02-api"),
        pytest.param("/mcp/", [BAD_HOST], HOST, id="GUARD-COMB-02-slash"),
        pytest.param(
            "/index.html", [GOOD_HOST, BAD_ORIGIN, BAD_SITE], None, id="GUARD-COMB-03"
        ),
        pytest.param("/api", [GOOD_HOST, BAD_ORIGIN], None, id="GUARD-COMB-03-api"),
        pytest.param(API, [GOOD_HOST], None, id="GUARD-COMB-04"),
        pytest.param(API, [GOOD_HOST, OK_ORIGIN], None, id="GUARD-COMB-05-origin"),
        pytest.param(API, [GOOD_HOST, OK_SITE], None, id="GUARD-COMB-05-site"),
        pytest.param(
            API, [GOOD_HOST, OK_ORIGIN, OK_SITE], None, id="GUARD-COMB-05-both"
        ),
        pytest.param(API, [GOOD_HOST, BAD_ORIGIN, OK_SITE], ORIGIN, id="GUARD-COMB-06"),
        pytest.param(API, [GOOD_HOST, OK_ORIGIN, BAD_SITE], ORIGIN, id="GUARD-COMB-07"),
        pytest.param(API, [BAD_HOST, BAD_ORIGIN], HOST, id="GUARD-ORDER-02"),
    ],
)
def test_combinations(path: str, pairs: list[tuple[str, str]], expected: str | None):
    """どこで何を確かめるか（番号は id）。"""
    assert checked(path, *pairs) == expected


async def pass_through(scope: dict[str, Any]) -> tuple[bool, list[Any]]:
    reached: list[bool] = []
    sent: list[Any] = []

    async def inner(scope: Scope, receive: Receive, send: Send) -> None:
        reached.append(True)

    async def receive() -> MutableMapping[str, Any]:
        return {"type": "http.disconnect"}

    async def send(message: MutableMapping[str, Any]) -> None:
        sent.append(dict(message))

    await BrowserGuard(inner, mcp_path="/mcp")(scope, receive, send)
    return bool(reached), sent


def asgi(kind: str, path: str, server: tuple[str, int] | None) -> dict[str, Any]:
    return {
        "type": kind,
        "method": "GET",
        "path": path,
        "headers": [(b"host", b"evil.example")],
        "server": server,
    }


@pytest.mark.anyio
@pytest.mark.parametrize(
    "scope",
    [
        pytest.param(asgi("http", "/mcp", ("127.0.0.1", PORT)), id="GUARD-COMB-01"),
        pytest.param(asgi("websocket", API, ("127.0.0.1", PORT)), id="GUARD-COMB-08"),
        pytest.param({"type": "lifespan"}, id="GUARD-COMB-08-lifespan"),
    ],
)
async def test_not_checked(scope: dict[str, Any]):
    """/mcp と、http でないものは、確かめずに渡す（番号は id）。"""
    reached, sent = await pass_through(scope)
    assert reached
    assert sent == []


@pytest.mark.anyio
async def test_unknown_server_port_is_refused():
    """GUARD-CAUSE-04：待ち受けのポートが分からなければ通さない。"""
    reached, sent = await pass_through(asgi("http", "/", None))
    assert not reached
    assert sent[0]["status"] == 421


# ---- 組み立てた app：順・形・ログ ----

EVIL = {"origin": "http://evil.example"}
RUNS = "/api/procedures/L/runs"


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("method", "path", "sent", "address", "status", "code"),
    [
        pytest.param(
            "GET", "/", {"host": "evil.example"}, "192.0.2.10", 403,
            "client_not_allowed", id="GUARD-ORDER-01",
        ),
        pytest.param(
            "GET", "/api/nothing", EVIL, "127.0.0.1", 403, ORIGIN,
            id="GUARD-ORDER-03",
        ),
        pytest.param(
            "OPTIONS", RUNS,
            {
                **EVIL,
                "access-control-request-method": "POST",
                "access-control-request-headers": "content-type",
            },
            "127.0.0.1", 403, ORIGIN, id="GUARD-ORDER-04",
        ),
        pytest.param(
            "POST", RUNS, {**EVIL, "content-type": "text/plain"}, "127.0.0.1", 403,
            ORIGIN, id="GUARD-ORDER-05",
        ),
        pytest.param(
            "POST", RUNS, {**EVIL, "content-type": "application/json"}, "127.0.0.1",
            403, ORIGIN, id="GUARD-CAUSE-02",
        ),
        pytest.param(
            "PUT", RUNS, {"content-type": "text/plain"}, "127.0.0.1", 405,
            "method_not_allowed", id="GUARD-ORDER-07",
        ),
        pytest.param(
            "GET", API, {"host": "evil.example:8100"}, "127.0.0.1", 421, HOST,
            id="GUARD-CAUSE-01",
        ),
        pytest.param(
            "GET", "/docs", {"host": "127.0.0.1"}, "127.0.0.1", 421, HOST,
            id="GUARD-CAUSE-03",
        ),
    ],
)  # fmt: skip
async def test_refused_by_the_app(  # noqa: PLR0913, PLR0917  表の一行をそのまま受ける
    method: str,
    path: str,
    sent: dict[str, str],
    address: str,
    status: int,
    code: str,
    problem_validator: Validator,
):
    """GUARD-FORM-01、GUARD-FORM-02：Problem で断り、再生を始めない（番号は id）。"""
    agent = FakeAgent()
    app = build(agent)
    await save(app, "L", SHOT)
    async with client(app, address) as http:
        response = await http.request(method, path, headers=sent, content=b"{}")
    assert response.status_code == status
    assert response.headers["content-type"] == "application/problem+json"
    problem_validator.validate(response.json())
    assert response.json()["code"] == code
    assert "evil" not in response.text
    assert_no_cors(response)
    assert agent.calls == []


def assert_no_cors(response: httpx.Response) -> None:
    allowed = [n for n in response.headers if n.startswith("access-control-")]
    assert allowed == []


@pytest.mark.anyio
async def test_no_response_allows_cors(tmp_path: Path):
    """GUARD-FORM-02：通った呼び出しにも、プリフライトにも、CORS の許可を付けない。"""
    (tmp_path / "index.html").write_text("<p>", encoding="utf-8")
    app = build(web_dir=tmp_path)
    await save(app, "L", SHOT)
    origin = {"origin": "http://127.0.0.1:8100"}
    async with client(app) as http:
        responses = [
            await http.get("/", headers=origin),
            await http.get(API, headers=origin),
            await http.options(RUNS, headers=origin),
            await http.post(RUNS, json={}, headers=origin),
            await http.get("/api/nothing", headers=origin),
        ]
    assert [r.status_code for r in responses] == [200, 200, 405, 200, 404]
    for response in responses:
        assert_no_cors(response)


@pytest.mark.anyio
async def test_refusal_is_logged_without_header_values(log_lines: Any):
    """GUARD-FORM-03：code とパスを出し、送られた値と問い合わせの文字列は出さない。"""
    app = build()
    async with client(app) as http:
        await http.get(f"{API}?token=SECRET1", headers=EVIL)
        await http.get("/", headers={"host": "SECRET2.example"})
        await http.get("/api/" + "a" * 500, headers=EVIL)
    lines = [line for line in log_lines() if "確かめで断った" in line]
    assert "（/api/procedures） code=origin_not_allowed" in lines[0]
    assert "（/） code=host_not_allowed" in lines[1]
    assert "a" * 201 not in lines[2]
    everything = "\n".join(log_lines())
    for secret in ("SECRET1", "SECRET2", "evil.example"):
        assert secret not in everything


def test_mcp_keeps_its_own_checks(mcp_url: str):
    """GUARD-FORM-04：/mcp は MCP の SDK の確かめのまま（今のまま）。"""
    accept = {"Accept": "application/json, text/event-stream"}
    listing = b'{"jsonrpc": "2.0", "id": 1, "method": "tools/list"}'
    json_type = {**accept, "Content-Type": "application/json"}
    origin = httpx.post(
        mcp_url, content=listing, headers={**json_type, **{"Origin": EVIL["origin"]}}
    )
    assert (origin.status_code, origin.text) == (403, "Invalid Origin header")
    other_port = httpx.post(
        mcp_url, content=listing, headers={**json_type, "Host": "localhost:9999"}
    )
    assert other_port.status_code == 200
    plain = httpx.post(
        mcp_url, content=listing, headers={**accept, "Content-Type": "text/plain"}
    )
    assert (plain.status_code, plain.text) == (400, "Invalid Content-Type header")
    options = httpx.options(mcp_url, headers={"Origin": "http://localhost:3000"})
    assert options.status_code == 405
    assert_no_cors(options)
