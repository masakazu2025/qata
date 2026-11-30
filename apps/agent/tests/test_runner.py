"""待つ時間の上限と、残っている撮る処理。docs/design/screenshot.md（SHOT-WAIT・SHOT-RANGE-02）。"""

from __future__ import annotations

import asyncio
import threading
import time
from collections.abc import Awaitable, Callable, Iterator
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest
from jsonschema import Draft202012Validator

from qata_agent import runner
from qata_agent.app import create_app
from qata_agent.problem import Code
from qata_agent.runner import TimedRunner
from qata_agent.windows.screenshot import CAPTURE_TIMEOUT, WORDING, ScreenshotError

from .conftest import make_client, png_bytes
from .test_app import assert_problem

TIMEOUT = 0.3
TIMEOUT_DETAIL = "画面を撮れなかった: 撮る処理が 0.3 秒のうちに終わらなかった"
BUSY_DETAIL = (
    "画面を撮れなかった: 前に撮り始めた処理が、0.3 秒を過ぎてもまだ終わっていない"
)


class Gates:
    """呼ばれるたびに、その回の門が開くまで止まる撮る処理。"""

    def __init__(self) -> None:
        self.calls = 0
        self.gates: list[threading.Event] = [threading.Event() for _ in range(10)]
        self.finished: list[threading.Event] = [threading.Event() for _ in range(10)]
        self._lock = threading.Lock()

    def __call__(self) -> bytes:
        with self._lock:
            n = self.calls
            self.calls += 1
        try:
            assert self.gates[n].wait(30), "門が開かなかった"
            return png_bytes()
        finally:
            self.finished[n].set()

    def open(self, n: int) -> None:
        self.gates[n].set()

    def open_all(self) -> None:
        for gate in self.gates:
            gate.set()


@pytest.fixture
def gates() -> Iterator[Gates]:
    g = Gates()
    yield g
    g.open_all()  # 残ったスレッドを止める


def client_and_runner(
    capture: Callable[[], bytes], timeout: float = TIMEOUT
) -> tuple[httpx.Client, TimedRunner]:
    app = create_app(capture, capture_timeout=timeout)
    client = make_client(app)
    state: TimedRunner = app.state.screenshot.runner
    return client, state


def wait_until(condition: Callable[[], bool], limit: float = 10.0) -> None:
    deadline = time.monotonic() + limit
    while not condition():
        assert time.monotonic() < deadline, "待っても、そうならなかった"
        time.sleep(0.01)


def test_timeout_is_shorter_than_server():
    """SHOT-RANGE-02：上限は 10 秒で、qata-server が待つ 15 秒より短い。"""
    assert CAPTURE_TIMEOUT == 10.0
    assert CAPTURE_TIMEOUT < 15
    state: TimedRunner = create_app().state.screenshot.runner
    assert state.timeout == CAPTURE_TIMEOUT


def test_capture_within_timeout_returns_result():
    """SHOT-WAIT-01・SHOT-WAIT-03・SHOT-RANGE-02：上限のうちに終われば、待って結果を返す。"""
    data = png_bytes(7, 7)

    def slow() -> bytes:
        time.sleep(0.1)
        return data

    client, state = client_and_runner(slow, timeout=2.0)
    res = client.get("/screenshot")
    assert res.status_code == 200
    assert res.content == data
    assert state.abandoned == 0


def test_capture_runs_in_its_own_thread():
    """SHOT-WAIT-01：撮る処理は、呼ばれるたびに新しいスレッドで始める。"""
    names: list[str] = []

    def capture() -> bytes:
        names.append(threading.current_thread().name)
        return png_bytes()

    client, _ = client_and_runner(capture)
    assert client.get("/screenshot").status_code == 200
    assert names == ["qata-capture"]


def test_errors_within_timeout_pass_through(problem_validator: Draft202012Validator):
    """SHOT-WAIT-03：上限のうちに撮る処理が投げた ScreenshotError は、そのまま返す。"""

    def fail() -> bytes:
        raise ScreenshotError("画面を撮れなかった: x")

    client, state = client_and_runner(fail)
    body = assert_problem(
        client.get("/screenshot"), Code.SCREENSHOT_FAILED, problem_validator
    )
    assert body["detail"] == "画面を撮れなかった: x"
    assert state.abandoned == 0


def test_timeout_then_busy_then_recovers(
    problem_validator: Draft202012Validator,
    gates: Gates,
    caplog: pytest.LogCaptureFixture,
):
    """SHOT-SEQ-05・SHOT-SEQ-06・SHOT-WAIT-05・SHOT-WAIT-02・SHOT-WAIT-08・ERR-CAUSE-14・ERR-CAUSE-15：
    上限を過ぎたら 503。残っている間はすぐ 503。終われば次は撮れる。"""
    client, state = client_and_runner(gates)

    started = time.monotonic()
    res = client.get("/screenshot")
    # Windows の時計の刻み（約 16 ミリ秒）の分だけ、短く測れることがある
    assert time.monotonic() - started >= TIMEOUT - 0.05
    body = assert_problem(res, Code.SCREENSHOT_FAILED, problem_validator)
    assert body["detail"] == TIMEOUT_DETAIL
    assert state.abandoned == 1

    # 残っている間は、撮り始めずにすぐ返す
    started = time.monotonic()
    res = client.get("/screenshot")
    assert time.monotonic() - started < TIMEOUT
    body = assert_problem(res, Code.SCREENSHOT_FAILED, problem_validator)
    assert body["detail"] == BUSY_DETAIL
    assert gates.calls == 1

    # 撮る処理が元に戻れば、次の呼び出しで撮れる
    gates.open(0)
    assert gates.finished[0].wait(5)
    wait_until(lambda: state.abandoned == 0)
    assert "上限を過ぎた撮る処理が終わった" in caplog.text
    gates.open(1)
    res = client.get("/screenshot")
    assert res.status_code == 200
    assert gates.calls == 2


def test_late_error_is_logged_with_type_and_message(caplog: pytest.LogCaptureFixture):
    """SHOT-WAIT-08・ERR-SECRET-02：上限を過ぎた撮る処理が例外で終わったら、型と文をログに。"""
    gate = threading.Event()
    finished = threading.Event()

    def capture() -> bytes:
        try:
            assert gate.wait(30)
            raise OSError("screen grab failed")
        finally:
            finished.set()

    client, state = client_and_runner(capture)
    res = client.get(
        "/screenshot?token=s3cret-query", headers={"Authorization": "s3cret-header"}
    )
    assert res.status_code == 503
    gate.set()
    assert finished.wait(5)
    wait_until(lambda: state.abandoned == 0)
    assert "例外で終わった: OSError: screen grab failed" in caplog.text
    assert "s3cret" not in caplog.text


def test_more_timeouts_are_counted(gates: Gates):
    """SHOT-WAIT-06・SHOT-WAIT-08：上限を過ぎた撮る処理は数えて、全部終わるまで残りあり。"""
    client, state = client_and_runner(gates)
    # 二つを同時に始め、どちらも上限を過ぎさせる
    with ThreadPoolExecutor(2) as pool:

        def get(_: int) -> httpx.Response:
            return client.get("/screenshot")

        results = list(pool.map(get, range(2)))
    assert [r.status_code for r in results] == [503, 503]
    assert sorted(r.json()["detail"] for r in results) == [TIMEOUT_DETAIL] * 2
    assert state.abandoned == 2

    gates.open(0)
    assert gates.finished[0].wait(5)
    wait_until(lambda: state.abandoned == 1)
    assert client.get("/screenshot").json()["detail"] == BUSY_DETAIL

    gates.open(1)
    assert gates.finished[1].wait(5)
    wait_until(lambda: state.abandoned == 0)
    gates.open(2)
    assert client.get("/screenshot").status_code == 200


def test_capture_started_before_timeout_still_returns(gates: Gates):
    """SHOT-WAIT-04：残りありになる前に始めた呼び出しは、上限のうちに終われば結果を返す。"""
    client, state = client_and_runner(gates, timeout=2.0)
    with ThreadPoolExecutor(2) as pool:
        stuck = pool.submit(client.get, "/screenshot")  # 0 回目：門を開けない
        wait_until(lambda: gates.calls == 1)
        time.sleep(1.0)  # 0 回目より 1 秒あとに始め、上限を過ぎるのを遅らせる
        late = pool.submit(client.get, "/screenshot")  # 1 回目：あとで開ける
        wait_until(lambda: gates.calls == 2)
        assert stuck.result(10).status_code == 503
        assert state.abandoned == 1
        gates.open(1)
        assert late.result(10).status_code == 200
    assert state.abandoned == 1


def test_finished_capture_is_not_counted(caplog: pytest.LogCaptureFixture):
    """SHOT-WAIT-07：空きのまま終わった撮る処理は数えず、終わったログも出さない。"""
    client, state = client_and_runner(png_bytes)
    for _ in range(3):
        assert client.get("/screenshot").status_code == 200
    assert state.abandoned == 0
    assert "上限を過ぎた撮る処理" not in caplog.text


def test_result_ready_at_timeout_is_returned(monkeypatch: pytest.MonkeyPatch):
    """SHOT-WAIT-05：上限を過ぎたちょうどそのときに終わっていたら、数えずに結果を返す。"""
    data = png_bytes(3, 3)
    finished = threading.Event()

    def capture() -> bytes:
        finished.set()
        return data

    async def late_wait_for(awaitable: Awaitable[object], timeout: float) -> None:  # noqa: ASYNC109  asyncio.wait_for と同じ引数で差し替える
        # 撮る処理が終わるのを待ってから、上限を過ぎたことにする
        assert asyncio.iscoroutine(awaitable)
        awaitable.close()
        assert finished.wait(5)
        time.sleep(0.05)  # noqa: ASYNC251  撮る処理のスレッドが先に進むよう、loop ごと止める
        raise TimeoutError

    monkeypatch.setattr(runner.asyncio, "wait_for", late_wait_for)
    r = TimedRunner(WORDING, timeout=0.1)
    assert asyncio.run(r.run(capture)) == data
    assert r.abandoned == 0
