import json

import pytest
from starlette.testclient import TestClient

from qata_server.app import create_app
from qata_server.settings import Settings
from tests.conftest import Recorder

HEADERS = {
    "Content-Type": "application/json",
    "Accept": "application/json, text/event-stream",
}
INIT = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-03-26",
        "capabilities": {},
        "clientInfo": {"name": "t", "version": "0"},
    },
}


def test_MCP_のパスはループバックでない_Origin_を_403_で断る() -> None:
    rec = Recorder()
    with TestClient(create_app(Settings(), transport=rec.transport())) as client:
        res = client.post(
            "/mcp",
            content=json.dumps(INIT),
            headers={**HEADERS, "Origin": "http://evil.example"},
        )
    assert res.status_code == 403
    assert rec.requests == []


@pytest.mark.parametrize("origin", [None, "http://127.0.0.1", "http://localhost:8100"])
def test_MCP_のパスは_Origin_がないかループバックなら_initialize_に応える(
    origin: str | None,
) -> None:
    headers = dict(HEADERS) if origin is None else {**HEADERS, "Origin": origin}
    with TestClient(create_app(Settings())) as client:
        res = client.post("/mcp", content=json.dumps(INIT), headers=headers)
    assert res.status_code == 200
    assert "qata-server" in res.text


def test_REST_のエンドポイントは置かない() -> None:
    with TestClient(create_app(Settings())) as client:
        assert client.get("/call").status_code == 404
        assert client.post("/call", json={}).status_code == 404
