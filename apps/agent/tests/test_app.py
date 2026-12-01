"""HTTP の口。docs/design/screenshot.md（SHOT-ROUTE）と docs/design/errors.md。"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

import httpx
import pytest
from jsonschema import Draft202012Validator
from PIL import ImageGrab
from starlette.exceptions import HTTPException

from qata_agent.app import create_app, is_loopback
from qata_agent.problem import KINDS, AgentError, Code
from qata_agent.session import ScreenState
from qata_agent.windows import screenshot
from qata_agent.windows.screenshot import REASONS, ScreenshotError, capture_png

from .conftest import LOCAL, make_client, png_bytes

FRAMEWORK_PATHS = ["/docs", "/redoc", "/openapi.json", "/docs/oauth2-redirect"]
# 契約の code のうち、detail を付けるもの（ERR-FORM-04）
WITH_DETAIL = {
    Code.CLIENT_NOT_ALLOWED,
    Code.INVALID_REQUEST,
    Code.POSITION_OUT_OF_SCREEN,
    Code.SCREENSHOT_FAILED,
    Code.INPUT_FAILED,
}


def client_for(
    capture: Callable[[], bytes] = png_bytes, client: tuple[str, int] = LOCAL
) -> httpx.Client:
    return make_client(create_app(capture), client)


def assert_problem(
    res: httpx.Response, code: Code, validator: Draft202012Validator
) -> dict[str, Any]:
    """ERR-FORM-01・02・03・04 をまとめて確かめる。"""
    assert res.headers["content-type"] == "application/problem+json"  # ERR-FORM-01
    body: dict[str, Any] = res.json()
    # ERR-FORM-02。jsonschema の型の stub が validate の引数に型を書いていない
    validator.validate(body)  # pyright: ignore[reportUnknownMemberType]
    assert body["type"] == "about:blank"
    assert body["code"] == code  # ERR-FORM-03
    assert body["status"] == res.status_code == KINDS[code].status
    assert body["title"] == KINDS[code].title
    assert ("detail" in body) is (code in WITH_DETAIL)  # ERR-FORM-04
    return body


@pytest.mark.parametrize("path", ["/screenshot", "/screenshot?x=1"])
def test_screenshot_returns_png(path: str):
    """SHOT-ROUTE-01・SHOT-SEQ-01：撮れたら 200 と PNG。問い合わせの文字列は見ない。"""
    data = png_bytes(8, 6)
    res = client_for(lambda: data).get(path)
    assert res.status_code == 200
    assert res.headers["content-type"] == "image/png"
    assert res.content == data


def test_screenshot_failed(problem_validator: Draft202012Validator):
    """ERR-CAUSE-09・ERR-FORM-04：撮れなかったら 503 と、理由の入った detail。"""

    def fail() -> bytes:
        raise ScreenshotError("画面を撮れなかった: screen grab failed")

    res = client_for(fail).get("/screenshot")
    body = assert_problem(res, Code.SCREENSHOT_FAILED, problem_validator)
    assert body["detail"] == "画面を撮れなかった: screen grab failed"


def test_agent_error_without_code_has_no_detail(
    problem_validator: Draft202012Validator,
):
    """ERR-CAUSE-12・ERR-FORM-04：code のない AgentError は detail なしの 500。"""

    def broken() -> bytes:
        raise AgentError("secret internals")

    res = client_for(broken).get("/screenshot")
    assert_problem(res, Code.INTERNAL_ERROR, problem_validator)
    assert "secret" not in res.text  # ERR-SECRET-03


def test_unexpected_error_is_internal_error(problem_validator: Draft202012Validator):
    """ERR-CAUSE-12・ERR-FORM-04：予期しない例外は 500。中の様子を漏らさない。"""

    def broken() -> bytes:
        raise RuntimeError("secret internals")

    res = client_for(broken).get("/screenshot")
    assert_problem(res, Code.INTERNAL_ERROR, problem_validator)
    assert "secret" not in res.text  # ERR-SECRET-03


def test_png_encoding_failure_is_internal_error(
    problem_validator: Draft202012Validator, monkeypatch: pytest.MonkeyPatch
):
    """ERR-CAUSE-11・SHOT-COMB-07：撮れた画像を PNG にできないときは 500。"""

    class Broken:
        def save(self, *args: object, **kwargs: object) -> None:
            raise ValueError("secret encoder")

    def grab(**kwargs: object) -> Broken:
        return Broken()

    monkeypatch.setattr(screenshot, "screen_state", lambda: ScreenState.AVAILABLE)
    monkeypatch.setattr(ImageGrab, "grab", grab)
    res = client_for(capture_png).get("/screenshot")
    assert_problem(res, Code.INTERNAL_ERROR, problem_validator)
    assert "secret" not in res.text


def test_other_http_error_is_internal_error(problem_validator: Draft202012Validator):
    """ERR-CAUSE-13：404・405 のほかの HTTP のエラーは 500。見出しはそのまま返す。"""
    app = create_app(png_bytes)

    @app.get("/teapot")
    def teapot() -> None:
        raise HTTPException(400, headers={"X-Reason": "kept"})

    client = make_client(app)
    res = client.get("/teapot")
    assert_problem(res, Code.INTERNAL_ERROR, problem_validator)
    assert res.headers["x-reason"] == "kept"


@pytest.mark.parametrize("method", ["GET", "POST", "DELETE"])
@pytest.mark.parametrize("path", ["/nothing", "/screenshot/extra"])
def test_not_found(problem_validator: Draft202012Validator, path: str, method: str):
    """ERR-CAUSE-03・SHOT-ROUTE-04：ないパスは、どのメソッドでも 404。"""
    res = client_for().request(method, path)
    assert_problem(res, Code.NOT_FOUND, problem_validator)


OTHER_METHODS = ["POST", "PUT", "DELETE", "PATCH", "OPTIONS"]


@pytest.mark.parametrize("method", [*OTHER_METHODS, "HEAD"])
def test_method_not_allowed(problem_validator: Draft202012Validator, method: str):
    """ERR-CAUSE-04・SHOT-ROUTE-02：/screenshot を GET 以外で呼ぶと 405。"""
    res = client_for().request(method, "/screenshot")
    assert res.status_code == 405
    assert res.headers["allow"] == "GET"
    if method != "HEAD":  # HEAD の応答には中身がない
        assert_problem(res, Code.METHOD_NOT_ALLOWED, problem_validator)


@pytest.mark.parametrize("method", OTHER_METHODS)
@pytest.mark.parametrize("path", FRAMEWORK_PATHS)
def test_framework_method_not_allowed(
    problem_validator: Draft202012Validator, path: str, method: str
):
    """ERR-CAUSE-04・SHOT-ROUTE-07：画面から試す口を GET・HEAD 以外で呼ぶと 405。"""
    res = client_for().request(method, path)
    assert_problem(res, Code.METHOD_NOT_ALLOWED, problem_validator)
    # 並びは決まらない
    assert set(res.headers["allow"].split(", ")) == {"GET", "HEAD"}


@pytest.mark.parametrize(
    "host",
    [
        pytest.param("192.168.0.10", id="ERR-CAUSE-01-private"),
        pytest.param("10.0.0.1", id="ERR-CAUSE-01-private-10"),
        pytest.param("8.8.8.8", id="ERR-CAUSE-01-global"),
        pytest.param("testclient", id="ERR-CAUSE-02-not-ip"),
    ],
)
@pytest.mark.parametrize("path", ["/screenshot", "/nothing", "/docs"])
def test_other_clients_are_refused(
    problem_validator: Draft202012Validator, host: str, path: str
):
    """SHOT-ROUTE-05・ERR-CAUSE-01・ERR-CAUSE-02：パスを見る前に 403。撮らない。"""
    called = False

    def capture() -> bytes:
        nonlocal called
        called = True
        return png_bytes()

    res = client_for(capture, client=(host, 50000)).get(path)
    body = assert_problem(res, Code.CLIENT_NOT_ALLOWED, problem_validator)
    assert body["detail"] == "同じ端末（127.0.0.1）からだけ受ける"
    assert not called


@pytest.mark.parametrize("host", ["127.0.0.1", "127.0.0.2", "::1"])
def test_loopback_clients_are_allowed(host: str):
    """SHOT-ROUTE-01：ループバックのアドレスなら、どれでも受ける。"""
    res = client_for(client=(host, 50000)).get("/screenshot")
    assert res.status_code == 200


@pytest.mark.parametrize(
    ("host", "expected"),
    [
        ("127.0.0.1", True),
        ("::1", True),
        ("0.0.0.0", False),
        ("192.168.0.10", False),
        (None, False),
        ("", False),
        ("localhost", False),
    ],
)
def test_is_loopback(host: str | None, expected: bool):
    """ERR-CAUSE-01・ERR-CAUSE-02：分からない相手・IP でない相手は断る。"""
    assert is_loopback(host) is expected


@pytest.mark.parametrize("method", ["GET", "HEAD"])
@pytest.mark.parametrize("path", FRAMEWORK_PATHS)
def test_docs_is_served(path: str, method: str):
    """SHOT-ROUTE-03：画面から試すための口は、GET と HEAD で 200。"""
    assert client_for().request(method, path).status_code == 200


@pytest.mark.parametrize("method", ["GET", "POST"])
def test_trailing_slash_is_not_found(
    problem_validator: Draft202012Validator, method: str
):
    """SHOT-ROUTE-06・ERR-CAUSE-03：/screenshot/ は送り直さずに 404。撮らない。"""
    called = False

    def capture() -> bytes:
        nonlocal called
        called = True
        return png_bytes()

    res = client_for(capture).request(method, "/screenshot/", follow_redirects=False)
    assert_problem(res, Code.NOT_FOUND, problem_validator)
    assert "location" not in res.headers
    assert not called


@pytest.mark.parametrize("path", ["/docs/", "/openapi.json/"])
def test_framework_trailing_slash_is_not_found(
    problem_validator: Draft202012Validator, path: str
):
    """SHOT-ROUTE-04：画面から試す口も、末尾に / を足すと 404。送り直さない。"""
    res = client_for().get(path, follow_redirects=False)
    assert_problem(res, Code.NOT_FOUND, problem_validator)


@pytest.mark.parametrize(
    "state",
    [
        pytest.param(ScreenState.LOCKED, id="ERR-CAUSE-05"),
        pytest.param(ScreenState.DISCONNECTED, id="ERR-CAUSE-06"),
        pytest.param(ScreenState.LOGGED_OFF, id="ERR-CAUSE-07"),
    ],
)
def test_not_visible_screen_is_screenshot_failed(
    problem_validator: Draft202012Validator,
    monkeypatch: pytest.MonkeyPatch,
    state: ScreenState,
):
    """SHOT-SEQ-02：撮る処理まで通して、撮れない状態は 200 でなく 503 になる。"""
    monkeypatch.setattr(screenshot, "screen_state", lambda: state)
    res = client_for(capture_png).get("/screenshot")
    body = assert_problem(res, Code.SCREENSHOT_FAILED, problem_validator)
    assert body["detail"] == "画面を撮れなかった: " + REASONS[state]


def test_slow_capture_within_timeout_is_waited_for():
    """SHOT-RANGE-02：上限（10 秒）より短ければ、遅くても待って返す。"""

    def slow() -> bytes:
        time.sleep(0.5)
        return png_bytes()

    res = client_for(slow).get("/screenshot")
    assert res.status_code == 200


@pytest.mark.parametrize("encoding", ["gzip", "br", "deflate", "gzip, deflate, br"])
def test_response_is_not_compressed(encoding: str):
    """SHOT-RANGE-03：Accept-Encoding を送られても、圧縮せずに PNG のまま返す。"""
    data = png_bytes(64, 64)
    res = client_for(lambda: data).get(
        "/screenshot", headers={"Accept-Encoding": encoding}
    )
    assert res.status_code == 200
    assert "content-encoding" not in res.headers
    assert res.content == data


def test_detail_does_not_echo_request(
    problem_validator: Draft202012Validator, caplog: pytest.LogCaptureFixture
):
    """ERR-SECRET-02：detail とそのログに、受けた要求の中身を入れない。"""

    def fail() -> bytes:
        raise ScreenshotError("画面を撮れなかった: screen grab failed")

    res = client_for(fail).get(
        "/screenshot?token=s3cret-query", headers={"Authorization": "s3cret-header"}
    )
    body = assert_problem(res, Code.SCREENSHOT_FAILED, problem_validator)
    assert body["detail"] == "画面を撮れなかった: screen grab failed"
    assert "s3cret" not in res.text
    assert "s3cret" not in caplog.text


def test_every_code_has_one_status_and_title():
    """ERR-FORM-03：code ごとに status と title が一つ。400・503 は二つの code。"""
    assert set(KINDS) == set(Code)
    expected = {
        Code.INVALID_REQUEST: (400, "Invalid request"),
        Code.POSITION_OUT_OF_SCREEN: (400, "Position out of screen"),
        Code.CLIENT_NOT_ALLOWED: (403, "Client not allowed"),
        Code.NOT_FOUND: (404, "Not found"),
        Code.METHOD_NOT_ALLOWED: (405, "Method not allowed"),
        Code.INTERNAL_ERROR: (500, "Internal error"),
        Code.SCREENSHOT_FAILED: (503, "Screenshot failed"),
        Code.INPUT_FAILED: (503, "Input failed"),
    }
    assert {c: (k.status, k.title) for c, k in KINDS.items()} == expected
