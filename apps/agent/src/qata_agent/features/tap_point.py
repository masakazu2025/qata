"""機能 tap_point。take_screenshot の画像の画素の一点を、タッチで触れて離す。

docs/design/tap.md。画面の状態（ロック中など）と、入るウィンドウは見ない。
"""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from ..core.feature import Feature
from ..core.problem import TouchInputFailedError
from ..core.touch import TouchPort
from ..windows.touch import WindowsTouch

Pixel = Annotated[int, Field(strict=True, ge=0)]


class TapPointArguments(BaseModel):
    """x・y は 0 以上の整数。ほかの欄・小数・負の数は invalid_arguments。"""

    model_config = ConfigDict(extra="forbid")

    x: Pixel
    y: Pixel


def tap_point(args: TapPointArguments, touch: TouchPort) -> None:
    try:
        shape = touch.shape()
    except Exception as e:
        raise TouchInputFailedError(
            f"画面の形を読めなかった（{type(e).__name__}）"
        ) from e  # TAP-SEQ-04
    point = shape.to_windows(args.x, args.y)  # TAP-SEQ-05 は PositionOutOfScreenError
    try:
        touch.tap(point)
    except Exception as e:
        raise TouchInputFailedError(
            f"タッチを送れなかった（{type(e).__name__}）"
        ) from e  # TAP-SEQ-02, TAP-SEQ-03


FEATURE = Feature(
    name="tap_point",
    arguments=TapPointArguments,
    run=lambda args: tap_point(args, WindowsTouch()),
)
