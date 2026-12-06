"""機能 take_screenshot。仮想画面を PNG 一枚に撮って返す。

docs/design/screenshot.md。
"""

from __future__ import annotations

import logging

from pydantic import BaseModel, ConfigDict

from ..core.feature import Feature, Image
from ..core.problem import ScreenshotFailedError, ScreenUnavailableError
from ..core.screen import REASONS, ScreenPort, ScreenState
from ..windows.screen import WindowsScreen

logger = logging.getLogger(__name__)


class TakeScreenshotArguments(BaseModel):
    """欄はない。ほかの欄があれば invalid_arguments。"""

    model_config = ConfigDict(extra="forbid")


def ensure_available(screen: ScreenPort) -> None:
    """使えない状態なら ScreenUnavailableError。読む処理が失敗したら使える側に倒す。"""
    try:
        state = screen.read_state()
    except Exception:
        logger.warning("画面の状態を読めなかったので、撮ってみる", exc_info=True)
        return
    if state is not ScreenState.AVAILABLE:
        raise ScreenUnavailableError(REASONS[state])


def take_screenshot(screen: ScreenPort) -> Image:
    ensure_available(screen)  # SHOT-COMB-05
    try:
        png = screen.capture_png()
    except Exception as e:
        ensure_available(screen)  # SHOT-COMB-04
        raise ScreenshotFailedError(
            f"画面を撮れなかった（{type(e).__name__}）"
        ) from e  # SHOT-COMB-03
    ensure_available(screen)  # SHOT-COMB-02
    return Image("image/png", png)  # SHOT-COMB-01


FEATURE = Feature(
    name="take_screenshot",
    arguments=TakeScreenshotArguments,
    run=lambda _args: take_screenshot(WindowsScreen()),
)
