from collections.abc import Sequence

import pytest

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


def test_KEY_SEQ_06_送る処理が例外なら理由を見分けず断る() -> None:
    """KEY-SEQ-06"""
    with pytest.raises(KeyInputFailedError) as e:
        press_keys(
            PressKeysArguments(keys=["CONTROL", "A"]), FakeKeyboard(OSError("x"))
        )
    assert e.value.detail == "キーを送れなかった（OSError）"


@pytest.mark.parametrize(
    "bad",
    [
        {"keys": ["A"]},
        {"keys": ["A", "A"]},
        {"keys": ["CONTROL", "ENTER"]},
    ],
    ids=["一つだけ", "同じ名前の二度", "一覧にない名前"],
)
def test_引数のkeysは二つ以上で重ならない一覧の名前だけ通しそれ以外を断る(
    bad: object,
) -> None:
    with pytest.raises(ValueError, match=r"keys|extra"):
        FEATURE.arguments.model_validate(bad)
