"""機能 take_screenshot。仮想画面を PNG 一枚に撮って返す。

docs/design/screenshot.md。画面の状態（ロック中など）は見ない。
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from ..core.feature import Feature, Image
from ..core.problem import ScreenshotFailedError
from ..core.screen import ScreenPort
from ..windows.screen import WindowsScreen


class TakeScreenshotArguments(BaseModel):
    """欄はない。ほかの欄があれば invalid_arguments。"""

    model_config = ConfigDict(extra="forbid")


def take_screenshot(screen: ScreenPort) -> Image:
    try:
        png = screen.capture_png()
    except Exception as e:
        raise ScreenshotFailedError(
            f"画面を撮れなかった（{type(e).__name__}）"
        ) from e  # SHOT-COMB-03
    return Image("image/png", png)  # SHOT-COMB-01


FEATURE = Feature(
    name="take_screenshot",
    arguments=TakeScreenshotArguments,
    run=lambda _args: take_screenshot(WindowsScreen()),
)
