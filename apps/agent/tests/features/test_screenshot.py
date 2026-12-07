import pytest

from qata_agent.core.feature import Image
from qata_agent.core.problem import ScreenshotFailedError
from qata_agent.features.screenshot import (
    FEATURE,
    TakeScreenshotArguments,
    take_screenshot,
)

PNG = b"\x89PNG-bytes"


class FakeScreen:
    """撮る呼び出しの数を数える。画面の状態を読む口は持たない（呼べば落ちる）。"""

    def __init__(self, capture: bytes | Exception = PNG) -> None:
        self.capture = capture
        self.captures = 0

    def capture_png(self) -> bytes:
        self.captures += 1
        if isinstance(self.capture, Exception):
            raise self.capture
        return self.capture


def test_SHOT_COMB_01_撮れたら画面の状態を読まずに画像をそのまま返す() -> None:
    """SHOT-COMB-01、SHOT-SEQ-01"""
    screen = FakeScreen()
    assert take_screenshot(screen) == Image("image/png", PNG)
    assert screen.captures == 1


def test_SHOT_COMB_03_撮る処理が例外なら理由を見分けずに撮れなかったとして断る() -> (
    None
):
    """SHOT-COMB-03、SHOT-SEQ-03"""
    with pytest.raises(ScreenshotFailedError) as e:
        take_screenshot(FakeScreen(capture=OSError("x")))
    assert e.value.detail == "画面を撮れなかった（OSError）"


def test_引数に欄があると断り空の引数は通す() -> None:
    with pytest.raises(ValueError, match="no_such_argument"):
        FEATURE.arguments.model_validate({"no_such_argument": 1})
    assert isinstance(FEATURE.arguments.model_validate({}), TakeScreenshotArguments)
