"""キーを押す引数の規則。図や表は docs/design/press-key.md の KEY-ARGS。"""

from __future__ import annotations

from typing import Any

import pytest

from qata_server.errors import Code, QataError
from qata_server.operations.model import parse_key_arguments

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
