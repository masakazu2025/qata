import pytest
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import PlainTextResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from qata_server.browser_guard import BrowserGuard


async def ok(_request: Request) -> PlainTextResponse:
    return PlainTextResponse("ok")


def client() -> TestClient:
    app = Starlette(routes=[Route("/mcp", ok, methods=["GET", "POST"])])
    app.add_middleware(BrowserGuard)
    return TestClient(app)


@pytest.mark.parametrize(
    "origin",
    [
        "http://127.0.0.1",
        "http://127.0.0.1:8100",
        "http://localhost:3000",
        "https://localhost",
        "http://[::1]:80",
        "HTTP://LocalHost:1",
    ],
)
def test_ループバックの_Origin_は断らない(origin: str) -> None:
    assert client().post("/mcp", headers={"Origin": origin}).status_code == 200


def test_Origin_のない要求は断らない() -> None:
    assert client().post("/mcp").status_code == 200


@pytest.mark.parametrize(
    "origin",
    [
        "http://evil.example",
        "null",
        "http://127.0.0.1.evil.example",
        "http://127.0.0.1@evil.example",
        "http://localhost:abc",
        "http://127.0.0.1/path",
        "ftp://127.0.0.1",
        "http://192.168.0.1:8100",
        "",
    ],
)
def test_ループバックでない_Origin_は_403_で断り中身を呼ばない(origin: str) -> None:
    res = client().post("/mcp", headers={"Origin": origin})
    assert res.status_code == 403
    assert res.text == "origin_not_allowed"


@pytest.mark.parametrize(
    ("origins", "status"),
    [
        pytest.param(["http://127.0.0.1", "http://localhost:1"], 200, id="両方"),
        pytest.param(["http://127.0.0.1", "http://evil.example"], 403, id="後が外"),
        pytest.param(["http://evil.example", "http://127.0.0.1"], 403, id="先が外"),
    ],
)
def test_Origin_が複数あるときは一つでもループバックでなければ断る(
    origins: list[str], status: int
) -> None:
    headers = [("Origin", origin) for origin in origins]
    assert client().post("/mcp", headers=headers).status_code == status


def test_GET_でも_Origin_を確かめる() -> None:
    assert (
        client().get("/mcp", headers={"Origin": "http://evil.example"}).status_code
        == 403
    )
