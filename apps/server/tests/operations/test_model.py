"""操作の引数の規則。図や表は press-key.md の KEY-ARGS と tap-screen.md の TAP-ARGS。"""

from __future__ import annotations

from typing import Any

import pytest

from qata_server.errors import Code, QataError
from qata_server.operations.model import (
    ScreenPosition,
    names_text,
    parse_key_arguments,
    parse_position_arguments,
)

NAMES = ("KeyA", "Digit1", "Enter")

OTHERS = "press_key が取らない引数："
MISSING = "press_key には引数 key が要る"
NOT_TEXT = "key は、キーの名前を文字で渡す"
NOT_LISTED = (
    "key が、受け付けるキーの名前でない。"
    "KeyboardEvent.code の値（KeyA・Digit1・Enter など）で渡す"
)


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        pytest.param({"x": 1}, OTHERS + "x", id="KEY-ARGS-01"),
        pytest.param(
            {"key": "KeyA", "b": 1, "a": 2}, OTHERS + "a, b", id="KEY-ARGS-01-sorted"
        ),
        pytest.param({"key": 1, "x": 1}, OTHERS + "x", id="KEY-ARGS-01-before-key"),
        pytest.param(None, MISSING, id="KEY-ARGS-02-none"),
        pytest.param({}, MISSING, id="KEY-ARGS-02"),
        *(
            pytest.param({"key": value}, NOT_TEXT, id=f"KEY-ARGS-03-{kind}")
            for kind, value in [
                ("number", 1),
                ("null", None),
                ("bool", True),
                ("list", ["KeyA"]),
                ("object", {"KeyA": 1}),
            ]
        ),
        *(
            pytest.param({"key": value}, NOT_LISTED, id=f"KEY-ARGS-04-{kind}")
            for kind, value in [
                ("modifier", "Ctrl"),
                ("lower", "keya"),
                ("empty", ""),
                ("space", " KeyA"),
                ("long", "K" * 10000),
            ]
        ),
    ],
)
def test_invalid_arguments(arguments: dict[str, Any] | None, message: str):
    """KEY-ARGS-01、KEY-ARGS-02、KEY-ARGS-03、KEY-ARGS-04、KEY-CAUSE-01

    上の行から順に見て、invalid_arguments で断る。一覧にない値は説明に載せない。
    """
    with pytest.raises(QataError) as info:
        parse_key_arguments(arguments, NAMES)
    assert info.value.code == Code.INVALID_ARGUMENTS
    assert info.value.message == message


@pytest.mark.parametrize("key", NAMES)
def test_listed_key_is_returned(key: str):
    """KEY-ARGS-05：一覧にある名前は、そのまま返す。"""
    assert parse_key_arguments({"key": key}, NAMES) == key


# ---- tap_screen（TAP-ARGS） ----

TAP_OTHERS = "tap_screen が取らない引数："
NOT_INTEGER = " は、整数で渡す（take_screenshot の画像の画素の位置）"
NEGATIVE = " は、0 以上で渡す（画像の左上が 0）"


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        pytest.param({"x": 1, "y": 2, "z": 3}, TAP_OTHERS + "z", id="TAP-ARGS-01"),
        pytest.param(
            {"x": 1, "y": 2, "b": 1, "a": 2},
            TAP_OTHERS + "a, b",
            id="TAP-ARGS-01-sorted",
        ),
        pytest.param({"x": "1", "key": 1}, TAP_OTHERS + "key", id="TAP-ARGS-01-first"),
        pytest.param(None, "tap_screen には引数 x, y が要る", id="TAP-ARGS-02-none"),
        pytest.param({}, "tap_screen には引数 x, y が要る", id="TAP-ARGS-02"),
        pytest.param({"y": 1}, "tap_screen には引数 x が要る", id="TAP-ARGS-02-x"),
        pytest.param({"x": -1}, "tap_screen には引数 y が要る", id="TAP-ARGS-02-y"),
        *(
            pytest.param(
                {"x": value, "y": 0}, "x" + NOT_INTEGER, id=f"TAP-ARGS-03-{kind}"
            )
            for kind, value in [
                ("fraction", 1.5),
                ("text", "10"),
                ("null", None),
                ("bool", True),
                ("list", [1]),
                ("object", {"x": 1}),
                ("inf", float("inf")),
                ("nan", float("nan")),
            ]
        ),
        pytest.param({"x": 1.5, "y": "1"}, "x, y" + NOT_INTEGER, id="TAP-ARGS-03-both"),
        pytest.param({"x": -1, "y": 1.5}, "y" + NOT_INTEGER, id="TAP-ARGS-03-first"),
        pytest.param({"x": -1, "y": 0}, "x" + NEGATIVE, id="TAP-ARGS-04"),
        pytest.param({"x": 0, "y": -1.0}, "y" + NEGATIVE, id="TAP-ARGS-04-float"),
        pytest.param({"x": -5, "y": -2}, "x, y" + NEGATIVE, id="TAP-ARGS-04-both"),
    ],
)
def test_invalid_position_arguments(arguments: dict[str, Any] | None, message: str):
    """TAP-ARGS-01、TAP-ARGS-02、TAP-ARGS-03、TAP-ARGS-04、TAP-CAUSE-01

    上の行から順に見て、invalid_arguments で断る。渡した値は説明に載せない。
    """
    with pytest.raises(QataError) as info:
        parse_position_arguments(arguments)
    assert info.value.code == Code.INVALID_ARGUMENTS
    assert info.value.message == message


@pytest.mark.parametrize(
    ("arguments", "position"),
    [
        pytest.param({"x": 0, "y": 0}, (0, 0), id="TAP-ARGS-05-origin"),
        pytest.param({"x": 1919, "y": 1079}, (1919, 1079), id="TAP-ARGS-05"),
        pytest.param({"x": 1.0, "y": 2.0}, (1, 2), id="TAP-ARGS-05-float"),
        pytest.param({"x": 10**30, "y": 0}, (10**30, 0), id="TAP-ARGS-05-huge"),
    ],
)
def test_position_is_returned(arguments: dict[str, Any], position: tuple[int, int]):
    """TAP-ARGS-05：0 以上の整数は、上限を確かめずにそのまま。1.0 は 1 にする。"""
    parsed = parse_position_arguments(arguments)
    assert parsed == ScreenPosition(*position)
    assert all(type(value) is int for value in parsed)


@pytest.mark.parametrize(
    ("names", "text"),
    [
        pytest.param(["a" * 40], "a" * 40, id="TAP-RANGE-01-limit"),
        pytest.param(["a" * 41], "a" * 40 + "…", id="TAP-RANGE-01"),
        pytest.param(list("abcde"), "a, b, c, d, e", id="TAP-RANGE-02-limit"),
        pytest.param(list("abcdefg"), "a, b, c, d, e ほか 2 個", id="TAP-RANGE-02"),
    ],
)
def test_names_text_is_cut(names: list[str], text: str):
    """TAP-RANGE-01、TAP-RANGE-02：名前は 40 文字・5 個までを並べ、超えた分は切る。"""
    assert names_text(names) == text


def test_long_other_name_is_cut_for_press_key():
    """KEY-ARGS-01、TAP-RANGE-01：press_key でも、取らない引数の長い名前は切る。"""
    with pytest.raises(QataError) as info:
        parse_key_arguments({"key": "KeyA", "z" * 10000: 1}, NAMES)
    assert info.value.message == OTHERS + "z" * 40 + "…"


def test_many_other_names_are_cut_for_tap_screen():
    """TAP-ARGS-01、TAP-RANGE-02：tap_screen でも、取らない引数の多い名前は切る。"""
    arguments = {"x": 0, "y": 0, **{f"n{i}": i for i in range(100)}}
    with pytest.raises(QataError) as info:
        parse_position_arguments(arguments)
    assert info.value.message == TAP_OTHERS + "n0, n1, n10, n11, n12 ほか 95 個"
