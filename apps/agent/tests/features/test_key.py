from collections.abc import Sequence

import pytest

from qata_agent.core.keys import KEY_NAMES
from qata_agent.core.problem import KeyInputFailedError
from qata_agent.features.key import FEATURE, PressKeyArguments, press_key


class FakeKeyboard:
    """押した名前を残す。画面の状態を読む口は持たない（呼べば落ちる）。"""

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.pressed: list[str] = []

    def press(self, key: str) -> None:
        self.pressed.append(key)
        if self.error is not None:
            raise self.error

    def press_all(self, keys: Sequence[str]) -> None:
        raise AssertionError("press_key は press_all を呼ばない")


def test_KEY_COMB_01_送れたらキーを一度だけ押してnullを返す() -> None:
    """KEY-COMB-01、KEY-SEQ-01"""
    keyboard = FakeKeyboard()
    press_key(PressKeyArguments(key="RETURN"), keyboard)
    assert keyboard.pressed == ["RETURN"]


def test_KEY_COMB_02_キーを送る処理が例外なら理由を見分けず断る() -> None:
    """KEY-COMB-02、KEY-SEQ-02"""
    with pytest.raises(KeyInputFailedError) as e:
        press_key(PressKeyArguments(key="A"), FakeKeyboard(OSError("x")))
    assert e.value.detail == "キーを送れなかった（OSError）"


def test_引数のkeyは一覧の名前だけ通し別名と小文字と余分な欄と欠けを断る() -> None:
    assert FEATURE.arguments.model_validate({"key": "A"})
    for bad in (
        {"key": "ENTER"},
        {"key": "ALT"},
        {"key": "a"},
        {"key": "OEM_1"},
        {"key": 1},
        {"key": "A", "extra": 1},
        {},
    ):
        with pytest.raises(ValueError, match=r"key|extra"):
            FEATURE.arguments.model_validate(bad)


def test_一覧の名前はみな引数として通る() -> None:
    for name in KEY_NAMES:
        FEATURE.arguments.model_validate({"key": name})
    assert len(set(KEY_NAMES)) == len(KEY_NAMES)
