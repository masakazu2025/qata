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


def test_SHOT_COMB_01_撮れたら画面の状態を読まずに画像を返す() -> None:
    """SHOT-COMB-01、SHOT-SEQ-01"""
    screen = FakeScreen([])
    assert take_screenshot(screen) == Image("image/png", PNG)
    assert screen.captures == 1


def test_SHOT_COMB_01_ロック中でも撮れたら画像を成功で返す() -> None:
    """SHOT-COMB-01、SHOT-SEQ-01（状態を読まないので、黒い画像も成功で返る）"""
    assert take_screenshot(FakeScreen([LOCKED])) == Image("image/png", PNG)


def test_SHOT_COMB_03_撮る処理が例外で画面が使えるなら撮れなかったとして断る() -> None:
    """SHOT-COMB-03、SHOT-SEQ-03"""
    with pytest.raises(ScreenshotFailedError):
        take_screenshot(FakeScreen([A], capture=OSError("x")))


@pytest.mark.parametrize(
    "state", [LOCKED, ScreenState.DISCONNECTED, ScreenState.LOGGED_OFF]
)
def test_SHOT_COMB_04_撮る処理が例外で画面が使えないなら画面が使えないとして断る(
    state: ScreenState,
) -> None:
    """SHOT-COMB-04、SHOT-SEQ-03"""
    with pytest.raises(ScreenUnavailableError) as e:
        take_screenshot(FakeScreen([state], capture=OSError("x")))
    assert e.value.detail == REASONS[state]


def test_SHOT_COMB_06_撮る処理が例外で画面の状態を読めないなら撮れなかったとして断り警告を出す(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """SHOT-COMB-06、SHOT-SEQ-03"""
    screen = FakeScreen([RuntimeError("y")], capture=OSError("x"))
    with pytest.raises(ScreenshotFailedError):
        take_screenshot(screen)
    assert "読めなかった" in caplog.text


def test_引数に欄があると断り空の引数は通す() -> None:
    with pytest.raises(ValueError, match="no_such_argument"):
        FEATURE.arguments.model_validate({"no_such_argument": 1})
    assert isinstance(FEATURE.arguments.model_validate({}), TakeScreenshotArguments)
