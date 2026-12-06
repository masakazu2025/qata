import pytest

from qata_agent.core.feature import Image
from qata_agent.core.problem import ScreenshotFailedError, ScreenUnavailableError
from qata_agent.core.screen import REASONS, ScreenState
from qata_agent.features.screenshot import (
    FEATURE,
    TakeScreenshotArguments,
    take_screenshot,
)

PNG = b"\x89PNG-bytes"
A = ScreenState.AVAILABLE
LOCKED = ScreenState.LOCKED


class FakeScreen:
    """読む状態を順に返し、撮る呼び出しの数を数える。"""

    def __init__(
        self, states: list[ScreenState | Exception], capture: bytes | Exception = PNG
    ) -> None:
        self.states = list(states)
        self.capture = capture
        self.captures = 0

    def read_state(self) -> ScreenState:
        state = self.states.pop(0)
        if isinstance(state, Exception):
            raise state
        return state

    def capture_png(self) -> bytes:
        self.captures += 1
        if isinstance(self.capture, Exception):
            raise self.capture
        return self.capture


def test_SHOT_COMB_01_撮る前も後も使えるなら画像を返す() -> None:
    """SHOT-COMB-01、SHOT-SEQ-01"""
    assert take_screenshot(FakeScreen([A, A])) == Image("image/png", PNG)


def test_SHOT_COMB_02_撮った後に使えなくなったら画像を捨てて断る() -> None:
    """SHOT-COMB-02、SHOT-SEQ-03"""
    with pytest.raises(ScreenUnavailableError):
        take_screenshot(FakeScreen([A, LOCKED]))


def test_SHOT_COMB_03_撮る処理が例外なら撮れなかったとして断る() -> None:
    """SHOT-COMB-03、SHOT-SEQ-03"""
    with pytest.raises(ScreenshotFailedError):
        take_screenshot(FakeScreen([A, A], capture=OSError("x")))


def test_SHOT_COMB_04_撮る処理が例外で後に使えないなら画面が使えないとして断る() -> (
    None
):
    """SHOT-COMB-04、SHOT-SEQ-03"""
    with pytest.raises(ScreenUnavailableError):
        take_screenshot(FakeScreen([A, LOCKED], capture=OSError("x")))


@pytest.mark.parametrize(
    "state", [LOCKED, ScreenState.DISCONNECTED, ScreenState.LOGGED_OFF]
)
def test_SHOT_COMB_05_撮る前に使えないなら撮らずに断る(state: ScreenState) -> None:
    """SHOT-COMB-05、SHOT-SEQ-02"""
    screen = FakeScreen([state])
    with pytest.raises(ScreenUnavailableError) as e:
        take_screenshot(screen)
    assert screen.captures == 0
    assert e.value.detail == REASONS[state]


def test_画面の状態を読む処理が例外なら警告を出して撮ってみる(
    caplog: pytest.LogCaptureFixture,
) -> None:
    screen = FakeScreen([RuntimeError("x"), RuntimeError("y")])
    assert take_screenshot(screen) == Image("image/png", PNG)
    assert "撮ってみる" in caplog.text


def test_引数に欄があると断り空の引数は通す() -> None:
    with pytest.raises(ValueError, match="no_such_argument"):
        FEATURE.arguments.model_validate({"no_such_argument": 1})
    assert isinstance(FEATURE.arguments.model_validate({}), TakeScreenshotArguments)
