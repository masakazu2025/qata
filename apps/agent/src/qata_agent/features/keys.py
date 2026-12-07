"""機能 press_keys。キーを同時押しする（並びの順に押し、逆の順に離す）。

docs/design/key.md。画面の状態（ロック中など）と、入るウィンドウは見ない。
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..core.feature import Feature
from ..core.keyboard import KeyboardPort
from ..core.keys import ensure_key_name
from ..core.problem import KeyInputFailedError
from ..windows.keyboard import WindowsKeyboard


class PressKeysArguments(BaseModel):
    """keys は二つ以上で、重ならない。ほかの欄・一覧にない名前は invalid_arguments。"""

    model_config = ConfigDict(extra="forbid")

    keys: list[str] = Field(min_length=2)

    @field_validator("keys")
    @classmethod
    def _known_unique_keys(cls, value: list[str]) -> list[str]:
        for name in value:
            ensure_key_name(name)
        if len(set(value)) != len(value):
            raise ValueError("duplicate key name")
        return value


def press_keys(args: PressKeysArguments, keyboard: KeyboardPort) -> None:
    try:
        keyboard.press_all(args.keys)
    except Exception as e:
        raise KeyInputFailedError(
            f"キーを送れなかった（{type(e).__name__}）"
        ) from e  # KEY-COMB-05, KEY-COMB-06


FEATURE = Feature(
    name="press_keys",
    arguments=PressKeysArguments,
    run=lambda args: press_keys(args, WindowsKeyboard()),
)
