"""POST /key-press のエンドポイント。docs/design/key-press.md（KEY-SEQ など）。"""

from __future__ import annotations

import threading
from collections.abc import Callable, Iterator

import httpx
import pytest
from jsonschema import Draft202012Validator

from qata_agent import log
from qata_agent.app import create_app
from qata_agent.problem import Code
from qata_agent.runner import TimedRunner
from qata_agent.session import REASONS, ScreenState
from qata_agent.windows import input as win_input
from qata_agent.windows.input import PRESS_TIMEOUT, press_key

from ..conftest import HEAD, LOCAL, Lines, make_client, png_bytes
from ..test_app import assert_problem
from ..test_runner import wait_until

Press = Callable[[str], None]


class Presses:
    """押す処理の偽物。押した名前を集める。"""

    def __init__(self) -> None:
        self.keys: list[str] = []

    def __call__(self, key: str) -> None:
        self.keys.append(key)


def client_for(
    press: Press, client: tuple[str, int] = LOCAL, timeout: float = PRESS_TIMEOUT
) -> httpx.Client:
    return make_client(create_app(press=press, press_timeout=timeout), client)


@pytest.fixture
def presses() -> Presses:
    return Presses()


@pytest.mark.parametrize("path", ["/key-press", "/key-press?x=1"])
def test_press_returns_key(presses: Presses, path: str):
    """KEY-ROUTE-01・KEY-SEQ-01・KEY-BODY-07：押せたら 200 と押したキーの名前。"""
    res = client_for(presses).post(path, json={"key": "KeyA"})
    assert res.status_code == 200
    assert res.headers["content-type"] == "application/json"
    assert res.json() == {"key": "KeyA"}
    assert presses.keys == ["KeyA"]


@pytest.mark.parametrize("content_type", ["text/plain", None])
def test_content_type_is_not_checked(presses: Presses, content_type: str | None):
    """KEY-BODY-08：Content-Type が JSON でなくても、本文が正しければ押す。"""
    headers = {"Content-Type": content_type} if content_type else {}
    res = client_for(presses).post(
        "/key-press", content=b'{"key": "Enter"}', headers=headers
    )
    assert res.status_code == 200
    assert presses.keys == ["Enter"]


def test_utf8_bom_is_accepted(presses: Presses):
    """KEY-BODY-01・KEY-BODY-07：頭の UTF-8 の BOM は外して読む。"""
    body = '{"key": "KeyA"}'.encode("utf-8-sig")
    assert client_for(presses).post("/key-press", content=body).status_code == 200
    assert presses.keys == ["KeyA"]


def test_large_body_is_accepted(presses: Presses):
    """KEY-RANGE-04：本文の大きさに上限を置かない。"""
    body = b'{"key": "Tab"' + b" " * 1_000_000 + b"}"
    assert client_for(presses).post("/key-press", content=body).status_code == 200


@pytest.mark.parametrize("method", ["GET", "HEAD", "PUT", "DELETE", "PATCH", "OPTIONS"])
def test_method_not_allowed(
    problem_validator: Draft202012Validator, presses: Presses, method: str
):
    """KEY-ROUTE-02・ERR-CAUSE-04：POST 以外は 405、Allow: POST。押さない。"""
    res = client_for(presses).request(method, "/key-press")
    assert res.status_code == 405
    assert res.headers["allow"] == "POST"
    if method != "HEAD":
        assert_problem(res, Code.METHOD_NOT_ALLOWED, problem_validator)
    assert presses.keys == []


@pytest.mark.parametrize("method", ["POST", "GET"])
def test_trailing_slash_is_not_found(
    problem_validator: Draft202012Validator, presses: Presses, method: str
):
    """KEY-ROUTE-03・ERR-CAUSE-03：/key-press/ は送り直さずに 404。押さない。"""
    res = client_for(presses).request(
        method, "/key-press/", json={"key": "KeyA"}, follow_redirects=False
    )
    assert_problem(res, Code.NOT_FOUND, problem_validator)
    assert "location" not in res.headers
    assert presses.keys == []


@pytest.mark.parametrize("host", ["192.168.0.10", "testclient"])
def test_other_clients_are_refused(
    problem_validator: Draft202012Validator, presses: Presses, host: str
):
    """KEY-ROUTE-04・ERR-CAUSE-01・ERR-CAUSE-02：パスを見る前に 403。押さない。"""
    res = client_for(presses, client=(host, 50000)).post(
        "/key-press", json={"key": "KeyA"}
    )
    assert_problem(res, Code.CLIENT_NOT_ALLOWED, problem_validator)
    assert presses.keys == []


NOT_JSON = "要求の本文が JSON として読めない"
NOT_OBJECT = "要求の本文が JSON のオブジェクトでない"
EXTRA = "要求の本文に、受け付けない欄がある（受け付けるのは key だけ）"
NO_KEY = "要求の本文に key がない"
NOT_STRING = "key が文字列でない"
NOT_LISTED = (
    "key が、受け付けるキーの名前の一覧（contracts/schemas/key-name.schema.json）にない"
)


@pytest.mark.parametrize(
    ("body", "detail"),
    [
        pytest.param(b"", NOT_JSON, id="KEY-BODY-01-ERR-CAUSE-16-empty"),
        pytest.param(b"key=s3cret", NOT_JSON, id="KEY-BODY-01-form"),
        pytest.param(b'{"key": "KeyA"', NOT_JSON, id="KEY-BODY-01-broken"),
        pytest.param(b'{"key": "\xff"}', NOT_JSON, id="KEY-BODY-01-not-utf8"),
        pytest.param(
            '{"key": "KeyA"}'.encode("utf-16"), NOT_JSON, id="KEY-BODY-01-utf16"
        ),
        pytest.param(
            '{"key": "KeyA"}'.encode("utf-32"), NOT_JSON, id="KEY-BODY-01-utf32"
        ),
        pytest.param(b"[" * 100_000, NOT_JSON, id="KEY-BODY-01-too-deep"),
        pytest.param(b'["KeyA"]', NOT_OBJECT, id="KEY-BODY-02-ERR-CAUSE-17-array"),
        pytest.param(b'"KeyA"', NOT_OBJECT, id="KEY-BODY-02-string"),
        pytest.param(b"null", NOT_OBJECT, id="KEY-BODY-02-null"),
        pytest.param(
            b'{"key": "KeyA", "s3cret": 1}', EXTRA, id="KEY-BODY-03-ERR-CAUSE-18"
        ),
        pytest.param(b'{"s3cret": "KeyA"}', EXTRA, id="KEY-BODY-03-no-key"),
        pytest.param(b"{}", NO_KEY, id="KEY-BODY-04-ERR-CAUSE-19"),
        pytest.param(b'{"key": 1}', NOT_STRING, id="KEY-BODY-05-ERR-CAUSE-20"),
        pytest.param(b'{"key": null}', NOT_STRING, id="KEY-BODY-05-null"),
        pytest.param(b'{"key": ["KeyA"]}', NOT_STRING, id="KEY-BODY-05-array"),
        pytest.param(b'{"key": "Ctrl"}', NOT_LISTED, id="KEY-BODY-06-ERR-CAUSE-21"),
        pytest.param(b'{"key": "keya"}', NOT_LISTED, id="KEY-BODY-06-lower"),
        pytest.param(b'{"key": ""}', NOT_LISTED, id="KEY-BODY-06-empty"),
        pytest.param(b'{"key": "s3cret"}', NOT_LISTED, id="KEY-BODY-06-secret"),
    ],
)
def test_invalid_body(
    problem_validator: Draft202012Validator,
    presses: Presses,
    caplog: pytest.LogCaptureFixture,
    body: bytes,
    detail: str,
):
    """KEY-SEQ-02・ERR-SECRET-02：本文の誤りは 400。押さない。値は載せない。"""
    res = client_for(presses).post(
        "/key-press", content=body, headers={"Content-Type": "application/json"}
    )
    problem = assert_problem(res, Code.INVALID_REQUEST, problem_validator)
    assert problem["detail"] == detail
    assert presses.keys == []
    assert "s3cret" not in res.text
    assert "s3cret" not in caplog.text


@pytest.mark.parametrize(
    "state",
    [
        pytest.param(ScreenState.LOCKED, id="ERR-CAUSE-22"),
        pytest.param(ScreenState.DISCONNECTED, id="ERR-CAUSE-23"),
        pytest.param(ScreenState.LOGGED_OFF, id="ERR-CAUSE-24"),
    ],
)
def test_not_deliverable_is_input_failed(
    problem_validator: Draft202012Validator,
    monkeypatch: pytest.MonkeyPatch,
    state: ScreenState,
):
    """KEY-SEQ-03・KEY-COMB-01：押す処理まで通して、押せない状態は 503 input_failed。"""

    def send(events: object) -> tuple[int, int]:
        raise AssertionError("送らない")

    monkeypatch.setattr(win_input, "screen_state", lambda: state)
    monkeypatch.setattr(win_input, "send_input", send)
    res = client_for(press_key).post("/key-press", json={"key": "KeyA"})
    problem = assert_problem(res, Code.INPUT_FAILED, problem_validator)
    assert problem["detail"] == "キーを押せなかった: " + REASONS[state]


def test_not_accepted_is_input_failed(
    problem_validator: Draft202012Validator, monkeypatch: pytest.MonkeyPatch
):
    """KEY-SEQ-04・ERR-CAUSE-25：Windows が受け付けなければ 503 input_failed。"""
    monkeypatch.setattr(win_input, "screen_state", lambda: ScreenState.AVAILABLE)

    def send(events: object) -> tuple[int, int]:
        return 0, 5

    monkeypatch.setattr(win_input, "send_input", send)
    res = client_for(press_key).post("/key-press", json={"key": "KeyA"})
    problem = assert_problem(res, Code.INPUT_FAILED, problem_validator)
    assert "送った 2 件のうち 0 件。エラー 5" in problem["detail"]


class Gate:
    """門が開くまで止まる押す処理。"""

    def __init__(self) -> None:
        self.open = threading.Event()
        self.finished = threading.Event()
        self.keys: list[str] = []

    def __call__(self, key: str) -> None:
        try:
            assert self.open.wait(30), "門が開かなかった"
            self.keys.append(key)
        finally:
            self.finished.set()


@pytest.fixture
def gate() -> Iterator[Gate]:
    g = Gate()
    yield g
    g.open.set()  # 残ったスレッドを止める


def test_timeout_then_busy_then_recovers(
    problem_validator: Draft202012Validator,
    gate: Gate,
    caplog: pytest.LogCaptureFixture,
):
    """KEY-SEQ-05・KEY-SEQ-06・KEY-WAIT-01・KEY-WAIT-02・KEY-WAIT-03・ERR-CAUSE-26・ERR-CAUSE-27。"""
    app = create_app(press=gate, press_timeout=0.3)
    client = make_client(app)
    runner: TimedRunner = app.state.key_press.runner

    res = client.post("/key-press", json={"key": "KeyA"})
    problem = assert_problem(res, Code.INPUT_FAILED, problem_validator)
    assert problem["detail"] == (
        "キーを押せなかった: 押す処理が 0.3 秒のうちに終わらなかった"
        "（あとで押されることがある）"
    )
    assert runner.abandoned == 1

    res = client.post("/key-press", json={"key": "KeyB"})
    problem = assert_problem(res, Code.INPUT_FAILED, problem_validator)
    assert problem["detail"] == (
        "キーを押せなかった: 前に押し始めた処理が、0.3 秒を過ぎてもまだ終わっていない"
    )
    # 本文の誤りは、残りありでも 400
    res = client.post("/key-press", json={"key": "Ctrl"})
    assert_problem(res, Code.INVALID_REQUEST, problem_validator)

    gate.open.set()
    assert gate.finished.wait(5)
    wait_until(lambda: runner.abandoned == 0)
    assert "上限を過ぎた押す処理が終わった（キーを押した。結果は捨てた）" in caplog.text
    assert gate.keys == ["KeyA"]  # 上限を過ぎた押す処理は、あとで押した
    assert client.post("/key-press", json={"key": "KeyC"}).status_code == 200
    assert gate.keys == ["KeyA", "KeyC"]


def test_stuck_capture_does_not_block_press(presses: Presses):
    """KEY-WAIT-04：撮る処理が残りありでも、キーは押せる。"""
    stuck = threading.Event()

    def capture() -> bytes:
        stuck.wait(30)
        return png_bytes()

    app = create_app(capture, capture_timeout=0.2, press=presses)
    client = make_client(app)
    try:
        assert client.get("/screenshot").status_code == 503
        assert app.state.screenshot.runner.abandoned == 1
        res = client.post("/key-press", json={"key": "Space"})
        assert res.status_code == 200
        assert presses.keys == ["Space"]
    finally:
        stuck.set()


def test_press_timeout_is_shorter_than_server():
    """KEY-RANGE-02：上限は 5 秒で、qata-server が待つ 15 秒より短い。"""
    assert PRESS_TIMEOUT == 5.0
    runner: TimedRunner = create_app().state.key_press.runner
    assert runner.timeout == PRESS_TIMEOUT < 15


def test_press_thread_has_operation(lines: Lines):
    """LOG-CTX-06・LOG-LEVEL-06：押す処理のスレッドにも operation。前とあとに info。"""
    seen: list[dict[str, str]] = []

    def press(key: str) -> None:
        seen.append(log.current())

    assert client_for(press).post("/key-press", json={"key": "KeyA"}).status_code == 200
    assert seen == [{"operation": "key_press"}]
    found = [x for x in lines.lines if " qata_agent.api.input " in x]
    rests = [m["rest"] for m in map(HEAD.match, found) if m and m["level"] == "INFO"]
    assert rests == [
        "キー KeyA を押す operation=key_press",
        "キー KeyA を押した operation=key_press",
    ]


@pytest.mark.parametrize(
    ("body", "code"),
    [
        pytest.param({"key": "Ctrl"}, "invalid_request", id="invalid"),
        pytest.param({"key": "KeyA"}, "input_failed", id="failed"),
    ],
)
def test_errors_are_warned_with_operation_and_code(
    lines: Lines, monkeypatch: pytest.MonkeyPatch, body: dict[str, str], code: str
):
    """LOG-LEVEL-05：invalid_request・input_failed の警告に operation と code。"""
    monkeypatch.setattr(win_input, "screen_state", lambda: ScreenState.LOCKED)
    res = client_for(press_key).post("/key-press", json=body)
    assert res.json()["code"] == code
    [line] = [x for x in lines.lines if " qata_agent.app " in x]
    match = HEAD.match(line)
    assert match, line
    assert match["level"] == "WARNING"
    assert match["rest"].endswith(f" operation=key_press code={code}")
