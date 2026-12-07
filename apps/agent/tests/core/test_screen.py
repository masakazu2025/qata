"""画像の位置から Windows の座標への直し。docs/design/tap.md の TAP-POS。"""

import pytest

from qata_agent.core.problem import PositionOutOfScreenError
from qata_agent.core.screen import Rect, ScreenShape

SINGLE = ScreenShape(Rect(0, 0, 1920, 1080), (Rect(0, 0, 1920, 1080),))
# プライマリの左に小さいモニター。左のモニターの下（y が 720 から）は隙間
LEFT = ScreenShape(
    Rect(-1280, 0, 1920, 1080), (Rect(0, 0, 1920, 1080), Rect(-1280, 0, 0, 720))
)
# プライマリの上に、縮めない画素で 3840 x 2160 のモニター
ABOVE = ScreenShape(
    Rect(0, -2160, 3840, 1080), (Rect(0, 0, 1920, 1080), Rect(0, -2160, 3840, 0))
)


@pytest.mark.parametrize(
    ("shape", "x", "y", "expected"),
    [
        pytest.param(SINGLE, 0, 0, (0, 0), id="TAP-POS-01-origin"),
        pytest.param(SINGLE, 1919, 1079, (1919, 1079), id="TAP-POS-01-last"),
        pytest.param(LEFT, 0, 0, (-1280, 0), id="TAP-POS-01-left-of-primary"),
        pytest.param(ABOVE, 3839, 0, (3839, -2160), id="TAP-POS-01-above-primary"),
    ],
)
def test_画像の位置に仮想画面の左上を足したWindowsの座標になる(
    shape: ScreenShape, x: int, y: int, expected: tuple[int, int]
) -> None:
    """TAP-POS-01"""
    assert shape.to_windows(x, y) == expected


@pytest.mark.parametrize(
    ("x", "y"),
    [
        pytest.param(1920, 0, id="TAP-POS-02"),
        pytest.param(0, 1080, id="TAP-POS-03"),
    ],
)
def test_画像の幅か高さの外は範囲だけを書いて断る(x: int, y: int) -> None:
    """TAP-POS-02、TAP-POS-03"""
    with pytest.raises(PositionOutOfScreenError) as e:
        SINGLE.to_windows(x, y)
    assert "0 ≤ x < 1920、0 ≤ y < 1080" in e.value.detail


def test_TAP_POS_04_モニターの間の隙間は断る() -> None:
    """TAP-POS-04"""
    with pytest.raises(PositionOutOfScreenError):
        LEFT.to_windows(0, 720)
    assert LEFT.to_windows(1279, 719) == (-1, 719)
