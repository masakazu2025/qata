"""同じ端末からだけ受ける口。

図や表は docs/design/mcp-endpoint.md（EP-COMB・EP-ADDR・EP-CAUSE）。
"""

from __future__ import annotations

from collections.abc import MutableMapping
from typing import Any

import httpx
import pytest
from starlette.types import Receive, Scope, Send

from qata_server.agent import AgentClient
from qata_server.app import create_app
from qata_server.loopback import LoopbackOnly, is_loopback

from .conftest import ACCEPT, LIST, agent_handler, fake_agent

# ---- EP-COMB・EP-CAUSE：相手の確かめ ----


@pytest.mark.anyio
async def test_other_host_is_refused(problem_validator: Any):
    """EP-SEQ-02、EP-COMB-03、EP-CAUSE-01：ほかの端末からは 403 の Problem で断る。"""
    app = create_app(AgentClient(transport=fake_agent(agent_handler)))
    transport = httpx.ASGITransport(app=app, client=("192.0.2.10", 50000))
    async with httpx.AsyncClient(
        transport=transport, base_url="http://127.0.0.1:8100"
    ) as c:
        response = await c.post("/mcp", json={})
    assert response.status_code == 403
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    problem_validator.validate(body)
    assert body["code"] == "client_not_allowed"
    assert "127.0.0.1" in body["detail"]


def test_wrong_host_header_is_refused(mcp_url: str):
    """EP-SEQ-03、EP-COMB-02、EP-CAUSE-03

    名前を偽って届く呼び出し（DNS リバインディング）は、SDK が 421 で断る。
    """
    response = httpx.post(
        mcp_url, json=LIST, headers={**ACCEPT, "Host": "evil.example"}
    )
    assert response.status_code == 421
    assert "Invalid Host header" in response.text


@pytest.mark.parametrize("host", ["127.0.0.1", "localhost"])
def test_loopback_host_names_pass(mcp_url: str, host: str):
    """EP-COMB-01：Host が 127.0.0.1・localhost なら通す（ポート付き）。"""
    port = mcp_url.split(":")[2].split("/")[0]
    response = httpx.post(
        mcp_url, json=LIST, headers={**ACCEPT, "Host": f"{host}:{port}"}
    )
    assert response.status_code == 200


@pytest.mark.parametrize(
    ("host", "expected"),
    [
        pytest.param("127.0.0.1", True, id="EP-ADDR-01"),
        pytest.param("127.0.0.2", True, id="EP-ADDR-02"),
        pytest.param("::1", True, id="EP-ADDR-03"),
        pytest.param("::ffff:127.0.0.1", True, id="EP-ADDR-04"),
        pytest.param("192.0.2.10", False, id="EP-ADDR-05"),
        pytest.param("testclient", False, id="EP-ADDR-06"),
        pytest.param(None, False, id="EP-ADDR-07"),
    ],
)
def test_is_loopback(host: str | None, expected: bool):
    """EP-ADDR（番号はパラメータの id）：ループバックの見分け。"""
    assert is_loopback(host) is expected


async def run_middleware(scope: dict[str, Any]) -> tuple[list[dict[str, Any]], bool]:
    reached: list[bool] = []

    async def inner(scope: Scope, receive: Receive, send: Send) -> None:
        reached.append(True)

    async def receive() -> MutableMapping[str, Any]:
        return {"type": f"{scope['type']}.connect"}

    sent: list[dict[str, Any]] = []

    async def send(message: MutableMapping[str, Any]) -> None:
        sent.append(dict(message))

    await LoopbackOnly(inner)(scope, receive, send)
    return sent, bool(reached)


@pytest.mark.anyio
async def test_http_without_client_is_refused():
    """EP-COMB-04：相手が分からない http は、403 で断る。"""
    scope: dict[str, Any] = {
        "type": "http",
        "method": "POST",
        "path": "/mcp",
        "headers": [],
    }
    sent, reached = await run_middleware(scope)
    assert reached is False
    assert sent[0]["type"] == "http.response.start"
    assert sent[0]["status"] == 403


@pytest.mark.anyio
async def test_websocket_from_loopback_passes():
    """EP-COMB-05：同じ端末からの websocket は通す。"""
    scope = {"type": "websocket", "path": "/mcp", "client": ("127.0.0.1", 50000)}
    sent, reached = await run_middleware(scope)
    assert reached is True
    assert sent == []


@pytest.mark.anyio
async def test_websocket_from_other_host_is_closed():
    """EP-COMB-06、EP-CAUSE-02：ほかの端末からの websocket は、受け入れる前に閉じる。"""
    scope = {"type": "websocket", "path": "/mcp", "client": ("192.0.2.10", 50000)}
    sent, reached = await run_middleware(scope)
    assert reached is False
    assert sent == [{"type": "websocket.close", "code": 1008}]


@pytest.mark.anyio
async def test_websocket_without_client_is_closed():
    """EP-COMB-07：相手が分からない websocket も閉じる。"""
    sent, reached = await run_middleware({"type": "websocket", "path": "/mcp"})
    assert reached is False
    assert sent == [{"type": "websocket.close", "code": 1008}]


@pytest.mark.anyio
async def test_lifespan_passes():
    """EP-COMB-08：lifespan は確かめずに通す。"""
    _, reached = await run_middleware({"type": "lifespan"})
    assert reached is True
