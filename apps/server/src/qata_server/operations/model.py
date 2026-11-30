"""キーを押す引数の規則。I/O はしない。

図や表は docs/design/press-key.md の KEY-ARGS。
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from typing import Any

from ..errors import Code, QataError

PRESS_KEY = "press_key"
KEY = "key"


def parse_key_arguments(
    arguments: Mapping[str, Any] | None, names: Collection[str]
) -> str:
    """引数から、押すキーの名前を取り出す。誤っていれば invalid_arguments。

    上の行から順に見る（KEY-ARGS-01〜04）。一覧にない値そのものは、説明に載せない。
    """
    args = arguments or {}
    others = sorted(name for name in args if name != KEY)
    if others:
        raise QataError(
            Code.INVALID_ARGUMENTS,
            f"{PRESS_KEY} が取らない引数：{', '.join(others)}",
        )
    if KEY not in args:
        raise QataError(Code.INVALID_ARGUMENTS, f"{PRESS_KEY} には引数 {KEY} が要る")
    key = args[KEY]
    if not isinstance(key, str):
        raise QataError(Code.INVALID_ARGUMENTS, f"{KEY} は、キーの名前を文字で渡す")
    if key not in names:
        raise QataError(
            Code.INVALID_ARGUMENTS,
            f"{KEY} が、受け付けるキーの名前でない。"
            "KeyboardEvent.code の値（KeyA・Digit1・Enter など）で渡す",
        )
    return key
