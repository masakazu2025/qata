"""操作（キーを押す・タップする）の引数の規則。I/O はしない。

図や表は docs/design/press-key.md の KEY-ARGS と、
docs/design/tap-screen.md の TAP-ARGS。
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from typing import Any, NamedTuple

from ..errors import Code, QataError

TAKE_SCREENSHOT = "take_screenshot"
PRESS_KEY = "press_key"
KEY = "key"
TAP_SCREEN = "tap_screen"
X = "x"
Y = "y"
WAIT = "wait"
MILLISECONDS = "milliseconds"
MIN_WAIT_MILLISECONDS = 1
MAX_WAIT_MILLISECONDS = 60000

# 説明に載せる、取らない引数の名前の上限（TAP-RANGE-01・02）
MAX_NAME_CHARS = 40
MAX_NAMES = 5


def parse_screenshot_arguments(arguments: Mapping[str, Any] | None) -> None:
    """take_screenshot は引数を取らない。あれば invalid_arguments（SHOT-ARGS）。"""
    if arguments:
        raise QataError(
            Code.INVALID_ARGUMENTS,
            f"{TAKE_SCREENSHOT} は引数を取らない：{names_text(sorted(arguments))}",
        )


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
            f"{PRESS_KEY} が取らない引数：{names_text(others)}",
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


class ScreenPosition(NamedTuple):
    """画面の位置。take_screenshot の画像の画素で、左上が (0, 0)。"""

    x: int
    y: int


def parse_position_arguments(arguments: Mapping[str, Any] | None) -> ScreenPosition:
    """引数から、タップする位置を取り出す。誤っていれば invalid_arguments。

    上の行から順に見る（TAP-ARGS-01〜04）。渡した値は、説明に載せない。
    """
    args = arguments or {}
    others = sorted(name for name in args if name not in (X, Y))
    if others:
        raise _invalid(f"{TAP_SCREEN} が取らない引数：{names_text(others)}")
    missing = [name for name in (X, Y) if name not in args]
    if missing:
        raise _invalid(f"{TAP_SCREEN} には引数 {', '.join(missing)} が要る")
    values: dict[str, int] = {}
    for name in (X, Y):
        value = as_integer(args[name])
        if value is not None:
            values[name] = value
    not_integer = [name for name in (X, Y) if name not in values]
    if not_integer:
        names = ", ".join(not_integer)
        raise _invalid(f"{names} は、整数で渡す（take_screenshot の画像の画素の位置）")
    negative = [name for name in (X, Y) if values[name] < 0]
    if negative:
        raise _invalid(f"{', '.join(negative)} は、0 以上で渡す（画像の左上が 0）")
    return ScreenPosition(values[X], values[Y])


def parse_wait_arguments(arguments: Mapping[str, Any] | None) -> int:
    """引数から、待つ時間（ミリ秒）を取り出す。誤っていれば invalid_arguments。

    上の行から順に見る（WAIT-ARGS-01〜04）。渡した値は、説明に載せない。
    """
    args = arguments or {}
    others = sorted(name for name in args if name != MILLISECONDS)
    if others:
        raise _invalid(f"{WAIT} が取らない引数：{names_text(others)}")
    if MILLISECONDS not in args:
        raise _invalid(f"{WAIT} には引数 {MILLISECONDS} が要る")
    value = as_integer(args[MILLISECONDS])
    if value is None:
        raise _invalid(f"{MILLISECONDS} は、整数で渡す（ミリ秒）")
    if not MIN_WAIT_MILLISECONDS <= value <= MAX_WAIT_MILLISECONDS:
        raise _invalid(
            f"{MILLISECONDS} は、{MIN_WAIT_MILLISECONDS}〜{MAX_WAIT_MILLISECONDS} "
            "の整数で渡す（ミリ秒）"
        )
    return value


def as_integer(value: object) -> int | None:
    """JSON Schema の integer として読めれば int、読めなければ None（TAP-ARGS-03・05）。

    小数の部分が 0 の数（1.0）は整数とする。真偽は int の一種だが、整数としない。
    """
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return None


def names_text(names: Sequence[str]) -> str:
    """取らない引数の名前を、長さと数を切って並べる（TAP-RANGE-01・02）。

    名前は呼ぶ側が決める文字なので、説明が長くならないようにする。
    """
    shown = [
        name if len(name) <= MAX_NAME_CHARS else name[:MAX_NAME_CHARS] + "…"
        for name in names[:MAX_NAMES]
    ]
    text = ", ".join(shown)
    if len(names) > MAX_NAMES:
        text += f" ほか {len(names) - MAX_NAMES} 個"
    return text


def _invalid(message: str) -> QataError:
    return QataError(Code.INVALID_ARGUMENTS, message)
