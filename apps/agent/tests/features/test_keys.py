from collections.abc import Sequence

import pytest

from qata_agent.core.keys import KEY_NAMES
from qata_agent.core.problem import KeyInputFailedError
from qata_agent.features.keys import FEATURE, PressKeysArguments, press_keys


class FakeKeyboard:
    """press_all に渡された並びを残す。press（一つ）は呼ばれたら落ちる。"""

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.calls: list[list[str]] = []

    def press(self, key: str) -> None:
        raise AssertionError("press_keys は press を呼ばない")

    def press_all(self, keys: Sequence[str]) -> None:
        self.calls.append(list(keys))
        if self.error is not None:
            raise self.error


def test_KEY_COMB_04_送れたら並びのまま一度だけ渡してnullを返す() -> None:
    """KEY-COMB-04、KEY-SEQ-04"""
    keyboard = FakeKeyboard()
    assert press_keys(PressKeysArguments(keys=["CONTROL", "A"]), keyboard) is None
    assert keyboard.calls == [["CONTROL", "A"]]


def test_KEY_COMB_05_送る処理が例外なら理由を見分けず断る() -> None:
    """KEY-COMB-05、KEY-SEQ-05、KEY-COMB-06、KEY-SEQ-06"""
    with pytest.raises(KeyInputFailedError) as e:
        press_keys(
            PressKeysArguments(keys=["CONTROL", "A"]), FakeKeyboard(OSError("x"))
        )
    assert e.value.detail == "キーを送れなかった（OSError）"


@pytest.mark.parametrize(
    "bad",
    [
        {"keys": ["A"]},
        {"keys": []},
        {"keys": ["A", "A"]},
        {"keys": ["CONTROL", "ENTER"]},
        {"keys": ["CONTROL", "a"]},
        {"keys": ["CONTROL", 1]},
        {"keys": "CONTROL"},
        {"keys": ["CONTROL", "A"], "extra": 1},
        {"key": "A"},
        {},
    ],
    ids=[
        "一つだけ",
        "空",
        "同じ名前の二度",
        "一覧にない名前",
        "小文字",
        "文字列でない要素",
        "配列でない",
        "余分な欄",
        "keyではなく旧欄",
        "欠け",
    ],
)
def test_引数のkeysは二つ以上で重ならない一覧の名前だけ通しそれ以外を断る(
    bad: object,
) -> None:
    with pytest.raises(ValueError, match=r"keys|extra"):
        FEATURE.arguments.model_validate(bad)


def test_一覧の名前の並びは引数として通り並びは保たれる() -> None:
    names = list(KEY_NAMES[:5])
    args = PressKeysArguments.model_validate({"keys": names})
    assert args.keys == names
    assert FEATURE.arguments is PressKeysArguments
