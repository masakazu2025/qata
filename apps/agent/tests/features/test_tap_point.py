import pytest

from qata_agent.core.problem import (
    PositionOutOfScreenError,
    TouchInputFailedError,
)
from qata_agent.core.screen import Rect, ScreenShape
from qata_agent.features.tap_point import FEATURE, TapPointArguments, tap_point

SHAPE = ScreenShape(Rect(-100, 0, 200, 50), (Rect(-100, 0, 200, 50),))


class FakeTouch:
    """触れた位置を残す。"""

    def __init__(
        self, shape: ScreenShape | Exception = SHAPE, tap: Exception | None = None
    ) -> None:
        self._shape = shape
        self._tap = tap
        self.taps: list[tuple[int, int]] = []

    def shape(self) -> ScreenShape:
        if isinstance(self._shape, Exception):
            raise self._shape
        return self._shape

    def tap(self, point: tuple[int, int]) -> None:
        self.taps.append(point)
        if self._tap is not None:
            raise self._tap


def test_TAP_SEQ_01_画像の位置を仮想画面の左上を足した座標で触れる() -> None:
    """TAP-SEQ-01、TAP-POS-01"""
    touch = FakeTouch()
    assert tap_point(TapPointArguments(x=10, y=5), touch) is None
    assert touch.taps == [(-90, 5)]


def test_TAP_SEQ_02_触れる処理が例外なら理由を見分けず断る() -> None:
    """TAP-SEQ-02"""
    with pytest.raises(TouchInputFailedError) as e:
        tap_point(TapPointArguments(x=0, y=0), FakeTouch(tap=OSError("x")))
    assert e.value.detail == "タッチを送れなかった（OSError）"


def test_TAP_SEQ_04_画面の形を読めなければ触れずに断る() -> None:
    """TAP-SEQ-04"""
    touch = FakeTouch(shape=OSError("x"))
    with pytest.raises(TouchInputFailedError):
        tap_point(TapPointArguments(x=0, y=0), touch)
    assert touch.taps == []


def test_TAP_SEQ_05_画面の外なら触れずに断る() -> None:
    """TAP-SEQ-05、TAP-POS-02。触れる前の範囲の確かめを外すと落ちる"""
    touch = FakeTouch()
    with pytest.raises(PositionOutOfScreenError):
        tap_point(TapPointArguments(x=300, y=0), touch)
    assert touch.taps == []


@pytest.mark.parametrize(
    "bad",
    [
        {"x": -1, "y": 0},
        {"x": 1.5, "y": 0},
        {"x": True, "y": 0},
        {"x": 0},
        {"x": 0, "y": 0, "z": 1},
    ],
    ids=["負", "小数", "真偽値", "yがない", "ほかの欄"],
)
def test_引数は0以上の整数のxとyだけを通しそれ以外を断る(bad: object) -> None:
    with pytest.raises(ValueError, match=r"x|y|extra"):
        FEATURE.arguments.model_validate(bad)
