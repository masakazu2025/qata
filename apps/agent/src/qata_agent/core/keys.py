"""press_key・press_keys が受けるキーの名前。契約の KeyName と同じ一覧。"""

from __future__ import annotations

# Windows の仮想キーコードの名前から VK_ を外したもの。別名は持たない。
# 配列で入る文字が変わる OEM のキー（OEM_1 など）は入れない
KEY_NAMES: tuple[str, ...] = (
    *"ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789",
    *(f"F{n}" for n in range(1, 25)),
    *(f"NUMPAD{n}" for n in range(10)),
    "MULTIPLY",
    "ADD",
    "SUBTRACT",
    "DECIMAL",
    "DIVIDE",
    "RETURN",
    "ESCAPE",
    "TAB",
    "SPACE",
    "BACK",
    "DELETE",
    "INSERT",
    "HOME",
    "END",
    "PRIOR",
    "NEXT",
    "LEFT",
    "UP",
    "RIGHT",
    "DOWN",
    "SHIFT",
    "LSHIFT",
    "RSHIFT",
    "CONTROL",
    "LCONTROL",
    "RCONTROL",
    "MENU",
    "LMENU",
    "RMENU",
    "LWIN",
    "RWIN",
    "APPS",
    "CAPITAL",
    "NUMLOCK",
    "SCROLL",
    "SNAPSHOT",
    "PAUSE",
)


def ensure_key_name(value: str) -> str:
    """一覧にある名前だけ通す。"""
    if value not in KEY_NAMES:
        raise ValueError("unknown key name")  # 送られた値は載せない
    return value
