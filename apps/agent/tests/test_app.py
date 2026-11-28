from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator

from qata_agent import screenshot
from qata_agent.app import create_app, is_loopback
from qata_agent.problem import KINDS, Code
from qata_agent.screenshot import ScreenshotError, capture_png
from qata_agent.session import ScreenState

from .conftest import png_bytes

LOCAL = ("127.0.0.1", 50000)


def client_for(capture=png_bytes, client=LOCAL) -> TestClient:
    return TestClient(create_app(capture), client=client, raise_server_exceptions=False)


def assert_problem(res, code: Code, validator: Draft202012Validator) -> dict:
    assert res.headers["content-type"] == "application/problem+json"
    body = res.json()
    validator.validate(body)
    assert body["code"] == code
    assert body["status"] == res.status_code == KINDS[code].status
    assert body["title"] == KINDS[code].title
    return body


def test_screenshot_returns_png():
    data = png_bytes(8, 6)
    res = client_for(lambda: data).get("/screenshot")
    assert res.status_code == 200
    assert res.headers["content-type"] == "image/png"
    assert res.content == data


def test_screenshot_failed(problem_validator):
    def fail() -> bytes:
        raise ScreenshotError("画面を撮れなかった: screen grab failed")

    res = client_for(fail).get("/screenshot")
    body = assert_problem(res, Code.SCREENSHOT_FAILED, problem_validator)
    assert "screen grab failed" in body["detail"]


def test_unexpected_error_is_internal_error(problem_validator):
    def broken() -> bytes:
        raise RuntimeError("secret internals")

    res = client_for(broken).get("/screenshot")
    body = assert_problem(res, Code.INTERNAL_ERROR, problem_validator)
    assert "secret" not in res.text
    assert "detail" not in body


def test_not_found(problem_validator):
    res = client_for().get("/nothing")
    assert_problem(res, Code.NOT_FOUND, problem_validator)


def test_method_not_allowed(problem_validator):
    res = client_for().post("/screenshot")
    assert_problem(res, Code.METHOD_NOT_ALLOWED, problem_validator)
    assert "GET" in res.headers["allow"]


@pytest.mark.parametrize("host", ["192.168.0.10", "10.0.0.1", "testclient"])
def test_other_clients_are_refused(problem_validator, host):
    called = False

    def capture() -> bytes:
        nonlocal called
        called = True
        return png_bytes()

    res = client_for(capture, client=(host, 50000)).get("/screenshot")
    assert_problem(res, Code.CLIENT_NOT_ALLOWED, problem_validator)
    assert not called


@pytest.mark.parametrize("host", ["127.0.0.1", "127.0.0.2", "::1"])
def test_loopback_clients_are_allowed(host):
    res = client_for(client=(host, 50000)).get("/screenshot")
    assert res.status_code == 200


@pytest.mark.parametrize(
    ("host", "expected"),
    [
        ("127.0.0.1", True),
        ("::1", True),
        ("0.0.0.0", False),
        (None, False),
        ("", False),
    ],
)
def test_is_loopback(host, expected):
    assert is_loopback(host) is expected


def test_docs_is_served():
    client = client_for()
    assert client.get("/docs").status_code == 200
    assert client.get("/openapi.json").status_code == 200


def test_locked_screen_is_screenshot_failed(problem_validator, monkeypatch):
    # 撮る処理まで通して、ロック中は黒い画像の 200 でなく screenshot_failed になる
    monkeypatch.setattr(screenshot, "screen_state", lambda: ScreenState.LOCKED)
    res = client_for(capture_png).get("/screenshot")
    body = assert_problem(res, Code.SCREENSHOT_FAILED, problem_validator)
    assert "ロック" in body["detail"]


def test_every_code_has_distinct_status():
    statuses = [kind.status for kind in KINDS.values()]
    assert set(KINDS) == set(Code)
    assert len(statuses) == len(set(statuses))
