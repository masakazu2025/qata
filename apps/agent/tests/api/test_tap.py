"""POST /tap のエンドポイント。docs/design/tap.md（TAP-SEQ など）。"""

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
from qata_agent.windows import touch as win_touch
from qata_agent.windows.input import PRESS_TIMEOUT, InputError
from qata_agent.windows.screen import PositionOutOfScreenError

from ..conftest import HEAD, LOCAL, Lines, make_client
from ..test_app import assert_problem
from ..test_runner import wait_until

TapAt = Callable[[int, int], None]


class Taps:
    """タップする処理の偽物。タップした位置を集める。"""

    def __init__(self) -> None:
        self.points: list[tuple[int, int]] = []

    def __call__(self, x: int, y: int) -> None:
        self.points.append((x, y))


def client_for(
    tap: TapAt, client: tuple[str, int] = LOCAL, timeout: float = PRESS_TIMEOUT
) -> httpx.Client:
    return make_client(create_app(tap=tap, input_timeout=timeout), client)


@pytest.fixture
def taps() -> Taps:
    return Taps()


@pytest.mark.parametrize("path", ["/tap", "/tap?x=1"])
def test_tap_returns_position(taps: Taps, path: str):
    """TAP-ROUTE-01・TAP-SEQ-01・TAP-BODY-11：タップできたら 200 とタップした位置。"""
    res = client_for(taps).post(path, json={"x": 120, "y": 0})
    assert res.status_code == 200
    assert res.headers["content-type"] == "application/json"
    assert res.json() == {"x": 120, "y": 0}
    assert taps.points == [(120, 0)]


@pytest.mark.parametrize(
    ("body", "content_type"),
    [
        pytest.param(b'{"x": 10.0, "y": 1e2}', "application/json", id="TAP-BODY-10"),
        pytest.param(b'{"y": 100, "x": 10}', "text/plain", id="content-type"),
        pytest.param('{"x": 10, "y": 100}'.encode("utf-8-sig"), None, id="bom"),
    ],
)
def test_body_variations_are_accepted(
    taps: Taps, body: bytes, content_type: str | None
):
    """TAP-BODY-10・TAP-BODY-01：整数の値の小数、Content-Type なし、BOM も受ける。"""
    headers = {"Content-Type": content_type} if content_type else {}
    res = client_for(taps).post("/tap", content=body, headers=headers)
    assert res.status_code == 200
    assert res.json() == {"x": 10, "y": 100}
    assert isinstance(res.json()["x"], int)
    assert taps.points == [(10, 100)]


def test_large_body_is_accepted(taps: Taps):
    """TAP-RANGE-05：本文の大きさに上限を置かない。"""
    body = b'{"x": 1, "y": 2' + b" " * 1_000_000 + b"}"
    assert client_for(taps).post("/tap", content=body).status_code == 200


@pytest.mark.parametrize("method", ["GET", "HEAD", "PUT", "DELETE", "PATCH", "OPTIONS"])
def test_method_not_allowed(
    problem_validator: Draft202012Validator, taps: Taps, method: str
):
    """TAP-ROUTE-02・ERR-CAUSE-04：POST 以外は 405、Allow: POST。タップしない。"""
    res = client_for(taps).request(method, "/tap")
    assert res.status_code == 405
    assert res.headers["allow"] == "POST"
    if method != "HEAD":
        assert_problem(res, Code.METHOD_NOT_ALLOWED, problem_validator)
    assert taps.points == []


@pytest.mark.parametrize("method", ["POST", "GET"])
def test_trailing_slash_is_not_found(
    problem_validator: Draft202012Validator, taps: Taps, method: str
):
    """TAP-ROUTE-03・ERR-CAUSE-03：/tap/ は送り直さずに 404。タップしない。"""
    res = client_for(taps).request(
        method, "/tap/", json={"x": 0, "y": 0}, follow_redirects=False
    )
    assert_problem(res, Code.NOT_FOUND, problem_validator)
    assert "location" not in res.headers
    assert taps.points == []


@pytest.mark.parametrize("host", ["192.168.0.10", "testclient"])
def test_other_clients_are_refused(
    problem_validator: Draft202012Validator, taps: Taps, host: str
):
    """TAP-ROUTE-04・ERR-CAUSE-01・ERR-CAUSE-02：パスを見る前に 403。タップしない。"""
    res = client_for(taps, client=(host, 50000)).post("/tap", json={"x": 0, "y": 0})
    assert_problem(res, Code.CLIENT_NOT_ALLOWED, problem_validator)
    assert taps.points == []


NOT_JSON = "要求の本文が JSON として読めない"
NOT_OBJECT = "要求の本文が JSON のオブジェクトでない"
EXTRA = "要求の本文に、受け付けない欄がある（受け付けるのは x と y だけ）"


def bad(body: bytes, detail: str, id: str) -> object:
    return pytest.param(body, detail, id=id)


@pytest.mark.parametrize(
    ("body", "detail"),
    [
        bad(b"", NOT_JSON, "TAP-BODY-01-ERR-CAUSE-30-empty"),
        bad(b"x=1&y=s3cret", NOT_JSON, "TAP-BODY-01-form"),
        bad('{"x": 1, "y": 2}'.encode("utf-16"), NOT_JSON, "TAP-BODY-01-utf16"),
        bad(b"[1, 2]", NOT_OBJECT, "TAP-BODY-02-ERR-CAUSE-31-array"),
        bad(b"null", NOT_OBJECT, "TAP-BODY-02-null"),
        bad(b'{"x": 1, "y": 2, "s3cret": 1}', EXTRA, "TAP-BODY-03-ERR-CAUSE-32"),
        bad(b'{"s3cret": 1}', EXTRA, "TAP-BODY-03-no-xy"),
        bad(b'{"y": 2}', "要求の本文に x がない", "TAP-BODY-04-ERR-CAUSE-33"),
        bad(b"{}", "要求の本文に x がない", "TAP-BODY-04-empty"),
        bad(b'{"x": 1}', "要求の本文に y がない", "TAP-BODY-05-ERR-CAUSE-33"),
        bad(b'{"x": 1.5, "y": 2}', "x が整数でない", "TAP-BODY-06-ERR-CAUSE-34"),
        bad(b'{"x": "10", "y": 2}', "x が整数でない", "TAP-BODY-06-string"),
        bad(b'{"x": true, "y": 2}', "x が整数でない", "TAP-BODY-06-bool"),
        bad(b'{"x": null, "y": 2}', "x が整数でない", "TAP-BODY-06-null"),
        bad(b'{"x": [1], "y": 2}', "x が整数でない", "TAP-BODY-06-array"),
        bad(b'{"x": NaN, "y": 2}', "x が整数でない", "TAP-BODY-06-nan"),
        bad(b'{"x": Infinity, "y": 2}', "x が整数でない", "TAP-BODY-06-inf"),
        bad(b'{"x": -1, "y": 2}', "x が負の数", "TAP-BODY-07-ERR-CAUSE-35"),
        bad(b'{"x": -1.0, "y": -1}', "x が負の数", "TAP-BODY-07-float"),
        bad(b'{"x": 1, "y": 0.5}', "y が整数でない", "TAP-BODY-08-ERR-CAUSE-34"),
        bad(b'{"x": 1, "y": false}', "y が整数でない", "TAP-BODY-08-bool"),
        bad(b'{"x": 1, "y": -7}', "y が負の数", "TAP-BODY-09-ERR-CAUSE-35"),
    ],
)
def test_invalid_body(
    problem_validator: Draft202012Validator,
    taps: Taps,
    caplog: pytest.LogCaptureFixture,
    body: bytes,
    detail: str,
):
    """TAP-SEQ-02・ERR-SECRET-02：本文の誤りは 400。タップしない。値は載せない。"""
    res = client_for(taps).post(
        "/tap", content=body, headers={"Content-Type": "application/json"}
    )
    problem = assert_problem(res, Code.INVALID_REQUEST, problem_validator)
    assert problem["detail"] == detail
    assert taps.points == []
    assert "s3cret" not in res.text
    assert "s3cret" not in caplog.text


@pytest.mark.parametrize(
    "state",
    [
        pytest.param(ScreenState.LOCKED, id="ERR-CAUSE-36"),
        pytest.param(ScreenState.DISCONNECTED, id="ERR-CAUSE-37"),
        pytest.param(ScreenState.LOGGED_OFF, id="ERR-CAUSE-38"),
    ],
)
def test_not_deliverable_is_input_failed(
    problem_validator: Draft202012Validator,
    monkeypatch: pytest.MonkeyPatch,
    state: ScreenState,
):
    """TAP-SEQ-03・TAP-COMB-01：タップする処理まで通して、できない状態は 503。"""

    def read_screen() -> object:
        raise AssertionError("範囲を見ない")

    monkeypatch.setattr(win_input, "screen_state", lambda: state)
    monkeypatch.setattr(win_touch, "read_screen", read_screen, raising=False)
    res = client_for(win_touch.tap).post("/tap", json={"x": 10**9, "y": 0})
    problem = assert_problem(res, Code.INPUT_FAILED, problem_validator)
    assert problem["detail"] == "タップできなかった: " + REASONS[state]


@pytest.mark.parametrize(
    ("error", "code"),
    [
        pytest.param(
            PositionOutOfScreenError("位置が画面の外: 範囲"),
            Code.POSITION_OUT_OF_SCREEN,
            id="TAP-SEQ-04",
        ),
        pytest.param(
            InputError("タップできなかった: 受け付けない"),
            Code.INPUT_FAILED,
            id="TAP-SEQ-05",
        ),
    ],
)
def test_tap_errors_become_problems(
    problem_validator: Draft202012Validator, error: Exception, code: Code
):
    """TAP-SEQ-04・TAP-SEQ-05・ERR-CAUSE-39・ERR-CAUSE-41：例外の文が detail になる。"""

    def tap(x: int, y: int) -> None:
        raise error

    res = client_for(tap).post("/tap", json={"x": 0, "y": 0})
    problem = assert_problem(res, code, problem_validator)
    assert problem["detail"] == str(error)


class Gate:
    """門が開くまで止まるタップする処理。"""

    def __init__(self) -> None:
        self.open = threading.Event()
        self.finished = threading.Event()
        self.points: list[tuple[int, int]] = []

    def __call__(self, x: int, y: int) -> None:
        try:
            assert self.open.wait(30), "門が開かなかった"
            self.points.append((x, y))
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
    """TAP-SEQ-06・TAP-SEQ-07・TAP-WAIT-01・TAP-WAIT-02・TAP-WAIT-03。

    ERR-CAUSE-43・ERR-CAUSE-44：上限を過ぎたら 503、残っている間も 503、終われば戻る。
    """
    app = create_app(tap=gate, input_timeout=0.3)
    client = make_client(app)
    runner: TimedRunner = app.state.tap.runner

    res = client.post("/tap", json={"x": 1, "y": 1})
    problem = assert_problem(res, Code.INPUT_FAILED, problem_validator)
    assert problem["detail"] == (
        "タップできなかった: タップする処理が 0.3 秒のうちに終わらなかった"
        "（あとでタップされることがある）"
    )
    assert runner.abandoned == 1

    res = client.post("/tap", json={"x": 2, "y": 2})
    problem = assert_problem(res, Code.INPUT_FAILED, problem_validator)
    assert problem["detail"] == (
        "タップできなかった: 前にタップし始めた処理が、"
        "0.3 秒を過ぎてもまだ終わっていない"
    )
    res = client.post("/tap", json={"x": -1, "y": 0})  # 本文の誤りは、残りありでも 400
    assert_problem(res, Code.INVALID_REQUEST, problem_validator)

    gate.open.set()
    assert gate.finished.wait(5)
    wait_until(lambda: runner.abandoned == 0)
    assert (
        "上限を過ぎたタップする処理が終わった（タップした。結果は捨てた）"
        in caplog.text
    )
    assert client.post("/tap", json={"x": 3, "y": 3}).status_code == 200
    assert gate.points == [(1, 1), (3, 3)]


def test_stuck_press_does_not_block_tap(taps: Taps):
    """TAP-WAIT-04：押す処理が残りありでも、タップできる。"""
    stuck = threading.Event()

    def press(key: str) -> None:
        stuck.wait(30)

    app = create_app(press=press, tap=taps, input_timeout=0.2)
    client = make_client(app)
    try:
        assert client.post("/key-press", json={"key": "KeyA"}).status_code == 503
        assert app.state.key_press.runner.abandoned == 1
        assert client.post("/tap", json={"x": 5, "y": 6}).status_code == 200
        assert taps.points == [(5, 6)]
    finally:
        stuck.set()


def test_tap_timeout_is_shorter_than_server():
    """TAP-RANGE-02：上限はキーと同じ 5 秒で、qata-server が待つ 15 秒より短い。"""
    runner: TimedRunner = create_app().state.tap.runner
    assert runner.timeout == PRESS_TIMEOUT == 5.0


def test_tap_thread_has_operation(lines: Lines):
    """LOG-CTX-07・LOG-LEVEL-09：処理のスレッドにも operation。前とあとに info。"""
    seen: list[dict[str, str]] = []

    def tap(x: int, y: int) -> None:
        seen.append(log.current())

    assert client_for(tap).post("/tap", json={"x": 7, "y": 8}).status_code == 200
    assert seen == [{"operation": "tap"}]
    found = [x for x in lines.lines if " qata_agent.api.tap " in x]
    rests = [m["rest"] for m in map(HEAD.match, found) if m and m["level"] == "INFO"]
    assert rests == [
        "位置 (7, 8) をタップする operation=tap",
        "位置 (7, 8) をタップした operation=tap",
    ]


@pytest.mark.parametrize(
    ("body", "error", "code"),
    [
        pytest.param({"x": -1, "y": 0}, None, "invalid_request", id="invalid"),
        pytest.param(
            {"x": 0, "y": 0},
            PositionOutOfScreenError("位置が画面の外"),
            "position_out_of_screen",
            id="out",
        ),
        pytest.param({"x": 0, "y": 0}, InputError("x"), "input_failed", id="failed"),
    ],
)
def test_errors_are_warned_with_operation_and_code(
    lines: Lines, body: dict[str, int], error: Exception | None, code: str
):
    """LOG-LEVEL-08：tap のエラーの警告に operation と code。"""

    def tap(x: int, y: int) -> None:
        if error:
            raise error

    res = client_for(tap).post("/tap", json=body)
    assert res.json()["code"] == code
    [line] = [x for x in lines.lines if " qata_agent.app " in x]
    match = HEAD.match(line)
    assert match, line
    assert match["level"] == "WARNING"
    assert match["rest"].endswith(f" operation=tap code={code}")
