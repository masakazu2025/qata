"""触れる・離すの送り方。InjectTouchInput を差し替えて、戻り値ごとの扱いを確かめる。"""

import pytest

from qata_agent.windows import screen as win_screen
from qata_agent.windows.touch import DOWN, UP, WindowsTouch

POINT = (-90, 5)
Result = tuple[bool, int] | Exception
OK = (True, 0)
NG = (False, 87)


class Fake:
    """初期化と送りを呼ばれた順に残し、決めた結果を返すか投げる。"""

    def __init__(self, init: Result, *sends: Result) -> None:
        self.init = init
        self.sends = list(sends)
        self.calls: list[tuple[str, int | None]] = []

    def initialize(self) -> tuple[bool, int]:
        self.calls.append(("init", None))
        return self._give(self.init)

    def send(self, point: tuple[int, int], flags: int) -> tuple[bool, int]:
        assert point == POINT
        self.calls.append(("send", flags))
        return self._give(self.sends.pop(0))

    @staticmethod
    def _give(result: Result) -> tuple[bool, int]:
        if isinstance(result, Exception):
            raise result
        return result


def touch(fake: Fake) -> WindowsTouch:
    return WindowsTouch(fake.initialize, fake.send)


def test_TAP_SEQ_01_初期化して触れる入力と離す入力を続けて送る() -> None:
    """TAP-SEQ-01"""
    fake = Fake(OK, OK, OK)
    touch(fake).tap(POINT)
    assert fake.calls == [("init", None), ("send", DOWN), ("send", UP)]


@pytest.mark.parametrize(
    ("fake", "calls"),
    [
        pytest.param(Fake(NG), [("init", None)], id="初期化"),
        pytest.param(Fake(OK, NG), [("init", None), ("send", DOWN)], id="触れる入力"),
    ],
)
def test_TAP_SEQ_02_触れる前に断られたら離す入力は送らずOSErrorを投げる(
    fake: Fake, calls: list[tuple[str, int | None]]
) -> None:
    """TAP-SEQ-02。触れていないので、離す入力を足すと落ちる"""
    with pytest.raises(OSError, match="受け付けなかった"):
        touch(fake).tap(POINT)
    assert fake.calls == calls


@pytest.mark.parametrize(
    "up", [pytest.param(NG, id="拒まれた"), pytest.param(OSError("x"), id="例外")]
)
def test_TAP_SEQ_03_触れたあとで離す入力が失敗したら離し直してから投げる(
    up: Result,
) -> None:
    """TAP-SEQ-03。離し直しを外すと落ちる"""
    fake = Fake(OK, OK, up, OK)
    with pytest.raises(OSError, match=r"離す入力|x"):
        touch(fake).tap(POINT)
    assert fake.calls[-2:] == [("send", UP), ("send", UP)]
    assert len(fake.calls) == 4


def test_TAP_SEQ_03_離し直しも失敗したら警告を残して投げる(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """TAP-SEQ-03"""
    fake = Fake(OK, OK, NG, OSError("y"))
    with pytest.raises(OSError, match="離す入力"):
        touch(fake).tap(POINT)
    assert "触れたまま" in caplog.text
    assert len(fake.calls) == 4


def test_TAP_SEQ_06_拡大率の状態に切り替えられなければ送らずにOSErrorを投げる(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """TAP-SEQ-06、TAP-SEQ-04。続ける形に戻すと落ちる"""
    monkeypatch.setattr(win_screen, "_set_dpi_context", lambda _context: 0)  # pyright: ignore[reportUnknownLambdaType, reportUnknownArgumentType]
    fake = Fake(OK, OK, OK)
    with pytest.raises(OSError, match="拡大率"):
        touch(fake).tap(POINT)
    assert fake.calls == []
    with pytest.raises(OSError, match="拡大率"):
        touch(fake).shape()
