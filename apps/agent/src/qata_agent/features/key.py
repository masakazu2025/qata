"""機能 press_key。キーを一つ、押して離す。

docs/design/key.md。画面の状態（ロック中など）と、入るウィンドウは見ない。
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, field_validator

from ..core.feature import Feature
from ..core.keyboard import KeyboardPort
from ..core.keys import KEY_NAMES
from ..core.problem import KeyInputFailedError
from ..windows.keyboard import WindowsKeyboard


class PressKeyArguments(BaseModel):
    """key は KEY_NAMES のどれか。ほかの欄・一覧にない名前は invalid_arguments。"""

    model_config = ConfigDict(extra="forbid")

    key: str

    @field_validator("key")
    @classmethod
    def _known_key(cls, value: str) -> str:
        if value not in KEY_NAMES:
            raise ValueError("unknown key name")  # 送られた値は載せない
        return value


def press_key(args: PressKeyArguments, keyboard: KeyboardPort) -> None:
    try:
        keyboard.press(args.key)
    except Exception as e:
        raise KeyInputFailedError(
            f"キーを送れなかった（{type(e).__name__}）"
        ) from e  # KEY-COMB-02, KEY-COMB-03


FEATURE = Feature(
    name="press_key",
    arguments=PressKeyArguments,
    run=lambda args: press_key(args, WindowsKeyboard()),
)
