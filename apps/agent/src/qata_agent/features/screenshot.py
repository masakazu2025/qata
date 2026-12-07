"""機能 take_screenshot。仮想画面を PNG 一枚に撮って返す。

docs/design/screenshot.md。画面の状態（ロック中など）は見ない。save_path を渡した
ときだけ、返すのと同じバイト列を端末にも書く。
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, field_validator

from ..core.feature import Feature, Image
from ..core.files import FileWritePort, require_absolute_path, write_bytes
from ..core.problem import ScreenshotFailedError
from ..core.screen import ScreenPort
from ..windows.file_write import WindowsFileWriter
from ..windows.screen import WindowsScreen


class TakeScreenshotArguments(BaseModel):
    """save_path は文字列（省くと書かない）。ほかの欄があれば invalid_arguments。"""

    model_config = ConfigDict(extra="forbid", strict=True)

    save_path: str | None = None

    @field_validator("save_path", mode="before")
    @classmethod
    def _reject_null(cls, value: object) -> object:
        """省くのと null は別。契約は文字列だけを認めるので、null は断る。"""
        if value is None:
            raise ValueError("save_path は文字列だけ（省くなら欄ごと省く）")
        return value


def take_screenshot(
    args: TakeScreenshotArguments, screen: ScreenPort, writer: FileWritePort
) -> Image:
    if args.save_path is not None:
        require_absolute_path(args.save_path)  # SHOT-SEQ-04。撮らない
    try:
        png = screen.capture_png()
    except Exception as e:
        raise ScreenshotFailedError(
            f"画面を撮れなかった（{type(e).__name__}）"
        ) from e  # SHOT-COMB-03
    if args.save_path is not None:  # SHOT-COMB-04, SHOT-SEQ-05。同じバイト列を書く
        write_bytes(args.save_path, png, writer)  # 失敗なら画像を返さない
    return Image("image/png", png)  # SHOT-COMB-01


FEATURE = Feature(
    name="take_screenshot",
    arguments=TakeScreenshotArguments,
    run=lambda args: take_screenshot(args, WindowsScreen(), WindowsFileWriter()),
)
